"""Synthetic HTTP fixtures; no network or mandatory API keys."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from unittest import mock
from argparse import Namespace
from contextlib import redirect_stdout
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / "scripts"))
import collect
import collection as m

HASH = "a" * 64
EVM_HASH = "0x" + HASH
BTC = "1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa"
TRON = "TLa2f6VPqDgRE67v1736s7bJ8Ray5wYjU7"
XRP = "rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh"


class Response(io.BytesIO):
    status = 200
    headers = {"Last-Modified": "fixture"}

    def __init__(self, body, url):
        super().__init__(body)
        self.url = url

    def geturl(self):
        return self.url


class HTTPFixtures:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def __call__(self, request, timeout):
        assert timeout == 25
        self.requests.append(request)
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        body = value if isinstance(value, bytes) else json.dumps(value).encode()
        return Response(body, request.full_url)


def rpc(value):
    return {"jsonrpc": "2.0", "id": 1, "result": value}


def evm():
    return ({"hash": EVM_HASH, "blockHash": "0x" + "b" * 64, "blockNumber": "0x1", "value": "0x20000000000001"},
            {"transactionHash": EVM_HASH, "blockHash": "0x" + "b" * 64, "blockNumber": "0x1", "status": "0x1", "logs": []})


def btc_tx(n=0):
    return {"txid": f"{n:064x}", "status": {"confirmed": True}, "vin": [{"is_coinbase": True}], "vout": [{"value": 1000, "scriptpubkey": "00"}]}


def xrp_row():
    return {"hash": HASH.upper(), "validated": True, "ledger_index": 20,
            "tx_json": {"TransactionType": "Payment", "Account": XRP, "Destination": XRP,
                        "SourceTag": 0, "DestinationTag": 42, "Amount": "999999999", "Flags": 131072},
            "meta": {"TransactionResult": "tesSUCCESS", "delivered_amount": "10"}}


class CollectionHTTPTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name)

    def collector(self, *values):
        http = HTTPFixtures(*values)
        return m.Collector(self.path, opener=http, sleep=lambda _: None), http

    def test_evm_all_chains_and_provenance(self):
        for chain, (chain_id, url) in m.EVM.items():
            with self.subTest(chain=chain):
                tx, receipt = evm()
                c, http = self.collector(rpc(hex(chain_id)), rpc(tx), rpc(receipt))
                result = m.evm_tx(c, chain, EVM_HASH)
                self.assertEqual(result["value_raw"], "9007199254740993")
                self.assertEqual(result["execution_status"], "success")
                methods = [json.loads(req.data)["method"] for req in http.requests]
                self.assertEqual(methods, ["eth_chainId", "eth_getTransactionByHash", "eth_getTransactionReceipt"])
                self.assertTrue(all(req.full_url == url and req.get_method() == "POST" for req in http.requests))
                for source in c.sources:
                    body = (self.path / source["artifact"]).read_bytes()
                    self.assertEqual(source["sha256"], hashlib.sha256(body).hexdigest())
                    self.assertEqual(source["bytes"], len(body))
                    self.assertIn("retrieved_at", source)

    def test_evm_wrong_network_stops(self):
        c, http = self.collector(rpc("0xa"))
        with self.assertRaisesRegex(collect.DataError, "chain ID"):
            m.evm_tx(c, "ethereum", EVM_HASH)
        self.assertEqual(len(http.requests), 1)

    def test_evm_errors_not_empty_success(self):
        for value in (rpc(None), {"jsonrpc": "2.0", "id": 1, "error": {"code": -32000}},
                      {"jsonrpc": "2.0", "id": 2, "result": "0x1"}, b"<html>blocked</html>"):
            c, _ = self.collector(value)
            with self.subTest(value=value), self.assertRaises(collect.DataError):
                m.evm_tx(c, "ethereum", EVM_HASH)
            self.assertTrue((self.path / "raw-001.json").exists())

    def test_evm_receipt_identity_block_and_status(self):
        for field, value in (("transactionHash", "0x" + "c" * 64), ("blockHash", None),
                             ("blockNumber", "0x2"), ("status", "0x2"), ("logs", None)):
            tx, receipt = evm()
            receipt[field] = value
            c, _ = self.collector(rpc("0x1"), rpc(tx), rpc(receipt))
            with self.subTest(field=field), self.assertRaises(collect.DataError):
                m.evm_tx(c, "ethereum", EVM_HASH)

    def test_evm_failed_is_not_native_receipt(self):
        tx, receipt = evm()
        receipt["status"] = "0x0"
        c, _ = self.collector(rpc("0x1"), rpc(tx), rpc(receipt))
        result = m.evm_tx(c, "ethereum", EVM_HASH)
        self.assertEqual(result["execution_status"], "failed")
        self.assertNotIn("delivered_amount", result)

    def test_evm_address_bounded_scan(self):
        tx, receipt = evm()
        tx.update({'from': '0x'+'a'*40, 'to':'0x'+'b'*40})
        block={'number':'0x1','timestamp':'0x1','hash':receipt['blockHash'],'transactions':[tx]}
        c, http=self.collector(rpc('0x1'),rpc('0x1'),rpc(block),rpc(receipt))
        result=m.evm_address(c,'ethereum',tx['from'],1)
        self.assertEqual(result['history_status'],'partial')
        self.assertEqual(result['block_range'],[1,1])
        self.assertEqual(len(result['transactions']),1)
        self.assertEqual(result['transactions'][0]['execution_status'],'success')
    def test_evm_address_unavailable_no_fake_calls(self):
        http = HTTPFixtures()
        out = self.path / "run"
        args = Namespace(command="evm-address", address="0x" + "a" * 40, chain="base", out=out)
        with redirect_stdout(io.StringIO()):
            code = m.run(args, opener=http)
        self.assertEqual(code, 2)
        self.assertFalse(http.requests)
        self.assertEqual(json.loads((out / "result.json").read_text())["status"], "unavailable")
        with self.assertRaises(FileExistsError):
            m.run(args, opener=http)

    def test_btc_bounded_history_and_cursor(self):
        summary = {"address": BTC, "chain_stats": {"tx_count": 26}, "mempool_stats": {"tx_count": 1}}
        page = [btc_tx(i) for i in range(25)]
        c, http = self.collector(summary, page)
        result = m.btc_address(c, BTC, 1)
        self.assertEqual(result["history_status"], "partial")
        self.assertEqual(result["next_cursor"], f"{24:064x}")
        c, http = self.collector(summary, page, [btc_tx(25)])
        result = m.btc_address(c, BTC, 2)
        self.assertEqual(result["history_status"], "exhausted_for_source")
        self.assertEqual(len(result["transactions"]), 26)
        self.assertTrue(http.requests[-1].full_url.endswith(f"/txs/chain/{24:064x}"))

    def test_btc_repeated_page_rejected(self):
        summary = {"address": BTC, "chain_stats": {"tx_count": 50}, "mempool_stats": {"tx_count": 0}}
        page = [btc_tx(i) for i in range(25)]
        c, _ = self.collector(summary, page, page)
        with self.assertRaisesRegex(collect.DataError, "Repeated"):
            m.btc_address(c, BTC, 2)

    def test_tron_two_streams_fingerprint_and_raw_values(self):
        normal = {"txID": HASH, "raw_data": {"contract": []}}
        token = {"transaction_id": HASH, "from": TRON, "to": TRON, "type": "Transfer",
                 "value": "900719925474099300", "token_info": {"decimals": 6, "address": TRON}}
        c, http = self.collector({"success": True, "data": [normal], "meta": {"fingerprint": "opaque+/="}},
                                {"success": True, "data": [], "meta": {}},
                                {"success": True, "data": [token], "meta": {}})
        result = m.tron_address(c, TRON, 2)
        self.assertEqual(result["streams"]["trc20"]["records"][0]["value"], token["value"])
        first = parse_qs(urlparse(http.requests[0].full_url).query)
        second = parse_qs(urlparse(http.requests[1].full_url).query)
        self.assertEqual(second.pop("fingerprint"), ["opaque+/="])
        self.assertEqual(first, second)
        self.assertIn("/transactions/trc20?", http.requests[2].full_url)

    def test_tron_application_errors_and_repeat(self):
        for bad in ({"success": False, "error": "quota", "data": []}, {"Error": "blocked"}, {}):
            c, _ = self.collector(bad)
            with self.assertRaises(collect.DataError):
                m.tron_address(c, TRON, 1)
        page = {"success": True, "data": [], "meta": {"fingerprint": "same"}}
        c, _ = self.collector(page, page)
        with self.assertRaisesRegex(collect.DataError, "Repeated"):
            m.tron_address(c, TRON, 3)

    def test_tron_tx_read_only_methods(self):
        c, http = self.collector({"txID": HASH, "raw_data": {}}, {"id": HASH, "blockNumber": 1, "log": []})
        result = m.tron_tx(c, HASH)
        self.assertEqual(result["execution_info"]["blockNumber"], 1)
        self.assertTrue(http.requests[0].full_url.endswith("/walletsolidity/gettransactionbyid"))
        self.assertTrue(http.requests[1].full_url.endswith("/wallet/gettransactioninfobyid"))
        self.assertEqual(json.loads(http.requests[0].data), {"value": HASH})
        c, _ = self.collector({})
        with self.assertRaises(collect.DataError):
            m.tron_tx(c, HASH)

    def test_xrpl_tx_tags_and_delivered_only(self):
        row = xrp_row()
        c, http = self.collector({"result": row})
        result = m.xrpl(c, Namespace(command="xrpl-tx", txid=HASH))
        tx = result["transaction"]
        self.assertEqual(tx["source_tag"], 0)
        self.assertEqual(tx["destination_tag"], 42)
        self.assertEqual(tx["delivered_amount"], {"asset": "XRP", "amount_raw": "10", "decimals": 6})
        self.assertEqual(json.loads(http.requests[0].data)["params"][0]["api_version"], 2)
        row["meta"]["delivered_amount"] = {"currency": "USD", "issuer": XRP, "value": "0.01"}
        self.assertEqual(m.xrpl_row(row)["delivered_amount"]["amount_decimal"], "0.01")

    def test_xrpl_never_falls_back_to_amount(self):
        for case in ("missing", "unavailable", "failed", "unvalidated", "nonpayment"):
            row = xrp_row()
            if case == "missing":
                del row["meta"]["delivered_amount"]
            elif case == "unavailable":
                row["meta"]["delivered_amount"] = "unavailable"
            elif case == "failed":
                row["meta"]["TransactionResult"] = "tecPATH_DRY"
            elif case == "unvalidated":
                row["validated"] = False
            else:
                row["tx_json"]["TransactionType"] = "OfferCreate"
            self.assertIsNone(m.xrpl_row(row)["delivered_amount"], case)

    def test_xrpl_account_marker_and_pinned_range(self):
        page = {"account": XRP, "ledger_index_min": 10, "ledger_index_max": 20,
                "transactions": [xrp_row()], "marker": {"ledger": 19, "seq": 2}}
        end = {**page, "transactions": []}
        del end["marker"]
        c, http = self.collector({"result": page}, {"result": end})
        result = m.xrpl(c, Namespace(command="xrpl-account", address=XRP, max_pages=2))
        self.assertEqual(result["history_status"], "exhausted_for_source")
        params = json.loads(http.requests[1].data)["params"][0]
        self.assertEqual(params["marker"], page["marker"])
        self.assertEqual((params["ledger_index_min"], params["ledger_index_max"]), (10, 20))

    def test_xrpl_error_is_not_empty_history(self):
        c, _ = self.collector({"result": {"status": "error", "error": "actNotFound"}})
        with self.assertRaises(collect.DataError):
            m.xrpl(c, Namespace(command="xrpl-account", address=XRP, max_pages=1))

    def test_transport_retries_and_error_raw(self):
        error = HTTPError("https://example.invalid", 429, "quota", {"Retry-After": "0"}, io.BytesIO(b'{"error":"quota"}'))
        c, http = self.collector(error, {"ok": True})
        self.assertEqual(c.get("https://example.invalid"), {"ok": True})
        source = c.sources[0]
        self.assertEqual(source["attempts"], 2)
        self.assertEqual((self.path / source["http_error_artifacts"][0]["artifact"]).read_bytes(), b'{"error":"quota"}')
        c, http = self.collector(URLError("offline"), URLError("offline"), URLError("offline"))
        with self.assertRaises(collect.DataError):
            c.get("https://example.invalid")
        self.assertEqual(len(http.requests), 3)

    def test_auth_no_retry_and_parse_failure_persisted(self):
        out = self.path / "run"
        args = Namespace(command="tron-tx", txid=HASH, out=out)
        http = HTTPFixtures(HTTPError("https://example.invalid", 403, "denied", {}, io.BytesIO(b"denied")))
        with redirect_stdout(io.StringIO()):
            self.assertEqual(m.run(args, opener=http), 2)
        source = json.loads((out / "source.json").read_text())["sources"][0]
        self.assertEqual(source["attempts"], 1)
        self.assertEqual(source["status"], "unavailable")
        self.assertTrue(source["http_error_artifacts"])
        out = self.path / "parse"
        args.out = out
        with redirect_stdout(io.StringIO()):
            self.assertEqual(m.run(args, opener=HTTPFixtures({"Error": "bad"})), 2)
        self.assertTrue((out / "raw-001.json").exists())
        self.assertEqual(json.loads((out / "source.json").read_text())["sources"][0]["transport_status"], "ok")

    def test_cli_validation_before_creating_directory(self):
        for argv in (["evm-tx", "--chain", "base", "--txid", HASH],
                     ["tron-address", "--address", "bad"],
                     ["btc-address", "--address", BTC, "--max-pages", "21"]):
            with redirect_stdout(io.StringIO()), mock.patch("sys.stderr", new=io.StringIO()):
                with self.assertRaises(SystemExit):
                    collect.main(argv + ["--out", str(self.path / "never")])
        self.assertFalse((self.path / "never").exists())


if __name__ == "__main__":
    unittest.main()
