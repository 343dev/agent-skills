"""Offline checks for bounded THORChain native endpoint verification."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / "scripts"))
import native_tracing


class Response:
    status = 200
    headers = {}
    def __init__(self, data):
        self.body = json.dumps(data).encode()
    def geturl(self): return "https://fixture.invalid/"
    def __enter__(self): return self
    def __exit__(self, *args): return None
    def read(self, size=-1): return self.body[:size]


class Fixtures:
    def __init__(self, *values): self.values = list(values); self.urls = []
    def __call__(self, request, timeout):
        self.urls.append(request.full_url)
        value = self.values.pop(0)
        return Response(value)


def report_for(chain, txid, address, amount, side="in"):
    endpoints = [{"chain": chain, "txID": txid, "address": address,
                  "coins": [{"asset": chain + "." + chain, "amount_raw": amount}]}]
    return {"sources": [], "evidence": [], "limitations": [], "protocol_actions": [{
        "id": "action-1", "evidence_ids": ["THOR-E1"],
        "in": endpoints if side == "in" else [], "out": endpoints if side == "out" else []
    }]}


class NativeTracingTests(unittest.TestCase):
    def run_check(self, report, fixture):
        with tempfile.TemporaryDirectory() as tmp:
            native_tracing.verify_native_actions(report, tmp, opener=fixture)
            return report

    def test_eth_inbound_requires_exact_receipt_value_and_address(self):
        txid, recipient = "a" * 64, "0x" + "1" * 40
        fixture = Fixtures(
            {"jsonrpc":"2.0", "id":1, "result":"0x1"},
            {"jsonrpc":"2.0", "id":1, "result":{"hash":"0x"+txid,"from":recipient,"to":"0x"+"2"*40,"value":"0xde0b6b3a7640000","blockHash":"0x"+"b"*64,"blockNumber":"0x1"}},
            {"jsonrpc":"2.0", "id":1, "result":{"transactionHash":"0x"+txid,"blockHash":"0x"+"b"*64,"blockNumber":"0x1","status":"0x1","logs":[]}},
            {"jsonrpc":"2.0", "id":1, "result":{"hash":"0x"+"b"*64,"timestamp":"0x6553f100"}})
        result = self.run_check(report_for("ETH", txid, recipient, "100000000"), fixture)
        check = result["native_protocol_checks"][0]
        self.assertEqual(check["status"], "matched")
        self.assertEqual(check["native_amount_raw"], "1000000000000000000")
        self.assertTrue(check["evidence_ids"])
        self.assertEqual(len(fixture.urls), 4)
        self.assertTrue(result['transactions'])
        self.assertTrue(all(s.get('origin') == 'LIVE' for s in result['sources']))
        self.assertEqual(result['native_observations'][0]['chain'], 'ethereum-mainnet')

    def test_xrpl_inbound_requires_delivered_amount(self):
        txid, address = "A" * 64, "rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh"
        fixture = Fixtures({"result":{"hash":txid,"validated":True,"ledger_index":10,
            "tx_json":{"TransactionType":"Payment","Account":address,"Destination":"rDestination"},
            "meta":{"TransactionResult":"tesSUCCESS","delivered_amount":"1000000"}}})
        result = self.run_check(report_for("XRP", txid, address, "100000000"), fixture)
        self.assertEqual(result["native_protocol_checks"][0]["status"], "matched")
        self.assertTrue(result["native_protocol_checks"][0]["match_fields"]["amount"])

    def test_btc_requires_exact_output_and_queries_outspend_and_spender(self):
        txid, spender, addr = "c"*64, "d"*64, "bc1qrecipient"
        btc = {"txid":txid,"status":{"confirmed":True,"block_time":1700000000},"vin":[{"is_coinbase":True}],
               "vout":[{"value":123,"scriptpubkey_address":addr}]}
        spent = {"spent":True,"txid":spender,"vin":0,"status":{"confirmed":True}}
        spending = {"txid":spender,"status":{"confirmed":True},"vin":[{"txid":txid,"vout":0}],"vout":[{"value":100}],"status":{"confirmed":True,"block_time":1700000001}}
        fixture = Fixtures(btc, spent, spending)
        result = self.run_check(report_for("BTC", txid, addr, "123", "out"), fixture)
        check = result["native_protocol_checks"][0]
        self.assertEqual(check["status"], "matched")
        self.assertEqual(check["vout"], 0)
        self.assertEqual(check["spending_txid"], spender)
        self.assertTrue(check["spending_transaction_consumes_outpoint"])
        self.assertTrue(any(url.endswith("/outspend/0") for url in fixture.urls))

    def test_btc_rejects_outspend_pointer_to_unrelated_transaction(self):
        txid, spender, addr = "c"*64, "d"*64, "bc1qrecipient"
        btc = {"txid":txid,"status":{"confirmed":True,"block_time":1700000000},"vin":[{"is_coinbase":True}],
               "vout":[{"value":123,"scriptpubkey_address":addr}]}
        spent = {"spent":True,"txid":spender,"vin":0,"status":{"confirmed":True}}
        spending = {"txid":spender,"status":{"confirmed":True,"block_time":1700000001},"vin":[{"txid":"e"*64,"vout":0}],"vout":[{"value":100}]}
        result = self.run_check(report_for("BTC", txid, addr, "123", "out"), Fixtures(btc, spent, spending))
        check = result["native_protocol_checks"][0]
        self.assertEqual(check["status"], "unavailable")
        self.assertIn("does not consume the exact checked outpoint", check["error"])

    def test_adopt_packet_conflict_does_not_mutate_report(self):
        event_id = "bitcoin-mainnet:" + "a"*64 + ":vout/0"
        existing = {"id": event_id, "from": "transaction", "to": "old", "asset": "native:BTC",
                    "amount_raw": "10", "decimals": 8, "source_id": "old", "evidence_ids": []}
        report = {"sources": [], "evidence": [], "nodes": [], "transactions": [existing], "flows": []}
        before = json.loads(json.dumps(report))
        packet = {"sources": [{"id": "S1"}], "evidence": [], "nodes": [],
                  "transactions": [{**existing, "to": "different", "source_id": "S1"}], "flows": []}
        with self.assertRaises(ValueError):
            native_tracing.adopt_packet(report, packet, "conflict")
        self.assertEqual(report, before)

    def test_partial_http_failure_is_reported_not_raised(self):
        fixture = Fixtures({"jsonrpc":"2.0","id":1,"result":"0x1"})
        result = self.run_check(report_for("ETH", "e"*64, "0x"+"1"*40, "1"), fixture)
        self.assertEqual(result["native_protocol_checks"][0]["status"], "unavailable")
        self.assertIn("error", result["native_protocol_checks"][0])

    def test_adopt_packet_namespaces_sources_and_merges_exact_events(self):
        report = {"sources": [], "evidence": [], "nodes": [], "transactions": [], "flows": []}
        packet = {"sources": [{"id": "S1", "url": "https://source.invalid"}],
                  "evidence": [{"id": "N1", "source_id": "S1", "evidence_ids": []}],
                  "nodes": [{"id": "address:bitcoin-mainnet:bc1q", "address": "bc1q", "kind": "address"}],
                  "transactions": [{"id": "bitcoin-mainnet:" + "a"*64 + ":vout/0",
                      "txid": "a"*64, "event_locator": "vout/0", "chain": "bitcoin-mainnet",
                      "from": "transaction", "to": "bc1q", "asset": "native:BTC",
                      "amount_raw": "10", "decimals": 8, "source_id": "S1", "evidence_ids": ["N1"]}],
                  "flows": []}
        mapping = native_tracing.adopt_packet(report, packet, "prior")
        self.assertEqual(report["transactions"][0]["source_id"], "prior-S1")
        self.assertEqual(report["transactions"][0]["evidence_ids"], ["prior-N1"])
        self.assertIn("address:bitcoin-mainnet:bc1q", [n["id"] for n in report["nodes"]])
        self.assertEqual(mapping["evidence_ids"]["N1"], "prior-N1")

    def test_eth_outbound_checks_recipient(self):
        txid, recipient, sender, block = 'a'*64, '0x'+'1'*40, '0x'+'2'*40, '0x'+'b'*64
        def envelope(result):
            return {'jsonrpc': '2.0', 'id': 1, 'result': result}
        fixture = Fixtures(envelope('0x1'), envelope({'hash': '0x'+txid, 'from': sender, 'to': recipient,
                            'value': '0xde0b6b3a7640000', 'blockHash': block, 'blockNumber': '0x1'}),
                           envelope({'transactionHash': '0x'+txid, 'blockHash': block, 'blockNumber': '0x1',
                                     'status': '0x1', 'logs': []}),
                           envelope({'hash': block, 'timestamp': '0x6553f100'}))
        result = self.run_check(report_for('ETH', txid, recipient, '100000000', 'out'), fixture)
        check = result['native_protocol_checks'][0]
        self.assertEqual((check['status'], check['native_address']), ('matched', recipient))
        self.assertTrue(result['native_observations'][0]['confirmed'])

    def test_xrp_outbound_checks_payment_destination(self):
        txid, address = 'A'*64, 'rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh'
        fixture = Fixtures({'result': {'hash': txid, 'validated': True, 'ledger_index': 10,
            'tx_json': {'TransactionType': 'Payment', 'Account': 'rSender', 'Destination': address},
            'meta': {'TransactionResult': 'tesSUCCESS', 'delivered_amount': '1000000'}}})
        check = self.run_check(report_for('XRP', txid, address, '100000000', 'out'), fixture)['native_protocol_checks'][0]
        self.assertEqual((check['status'], check['native_address']), ('matched', address))

    def test_btc_inbound_refuses_multi_sender_allocation(self):
        txid, address = 'a'*64, 'bc1qsender'
        tx = {'txid': txid, 'status': {'confirmed': True, 'block_time': 1700000000},
              'vin': [{'txid': 'b'*64, 'vout': 0, 'prevout': {'scriptpubkey_address': address, 'value': 400}}],
              'vout': [{'scriptpubkey_address': 'bc1qvault', 'value': 300},
                       {'scriptpubkey_address': address, 'value': 90}]}
        check = self.run_check(report_for('BTC', txid, address, '300'), Fixtures(tx))['native_protocol_checks'][0]
        self.assertEqual(check['status'], 'matched')
        tx['vin'].append({'txid': 'c'*64, 'vout': 0, 'prevout': {'scriptpubkey_address': 'bc1qother', 'value': 30}})
        check = self.run_check(report_for('BTC', txid, address, '300'), Fixtures(tx))['native_protocol_checks'][0]
        self.assertEqual(check['status'], 'mismatch')

    def test_non_native_direction_is_ignored(self):
        report = report_for("TRON", "a"*64, "T"+"1"*33, "1", "out")
        self.run_check(report, Fixtures())
        self.assertEqual(report["native_protocol_checks"], [])


if __name__ == "__main__": unittest.main()
