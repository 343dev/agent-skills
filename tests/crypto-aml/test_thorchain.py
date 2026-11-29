"""Offline tests for bounded THORChain discovery and exact evidence links."""
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import urlparse, parse_qs, unquote

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / "scripts"))
import thorchain
import cross_chain

TX = "a" * 64
TX2 = "b" * 64


class Response:
    status = 200
    def __init__(self, value):
        self.body = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return None
    def read(self, size=-1): return self.body[:size]


def action(txid=TX):
    return {"type": "swap", "status": "success", "date": "1735689600000000000", "height": "100",
            "in": [{"txID": txid, "address": "thor1source", "coins": [{"asset": "BTC.BTC", "amount": "100000001"}]}],
            "out": [{"txID": TX2, "address": "thor1vault", "coins": [{"asset": "ETH.ETH", "amount": "99"}]}],
            "metadata": {"swap": {"liquidityFee": "3", "futureField": {"x": 1}}, "custom": {"keep": True}}}


def envelope(rows): return {"count": str(len(rows)), "actions": rows}


class ThorchainTests(unittest.TestCase):
    def test_01_action_has_no_action_level_txid(self):
        row = thorchain._action(action(), "E1", "address=x", 0, 0)
        self.assertNotIn("txid", row)
        self.assertEqual(row["in"][0]["txID"], TX)

    def test_02_canonical_id_stable(self):
        self.assertEqual(thorchain._action(action(), "E1", "q", 0, 0)["id"], thorchain._action(action(), "E1", "q", 0, 0)["id"])

    def test_03_query_and_index_do_not_duplicate_action(self):
        self.assertEqual(thorchain._action(action(), "E1", "q", 0, 0)["id"], thorchain._action(action(), "E1", "q", 0, 1)["id"])

    def test_04_amount_exact_string_units(self):
        coin = thorchain._action(action(), "E1", "q", 0, 0)["in"][0]["coins"][0]
        self.assertEqual((coin["amount_raw"], coin["decimals"]), ("100000001", 8))

    def test_05_float_amount_not_coerced(self):
        self.assertIsNone(thorchain._amount(1.25))

    def test_06_unknown_metadata_preserved(self):
        row = thorchain._action(action(), "E1", "q", 0, 0)
        self.assertEqual(row["metadata"]["swap"]["futureField"], {"x": 1})
        self.assertEqual(row["metadata"]["custom"], {"keep": True})

    def test_07_invalid_action_is_rejected(self):
        with self.assertRaises(ValueError): thorchain._action({}, "E1", "q", 0, 0)

    def test_08_bad_endpoint_hash_is_rejected(self):
        row = action("not-a-hash")
        with self.assertRaises(ValueError): thorchain._action(row, "E1", "q", 0, 0)

    def test_09_subject_page_query_and_hash_evidence(self):
        calls = []
        def opener(req, timeout):
            calls.append(req.full_url)
            return Response(envelope([action()]))
        with tempfile.TemporaryDirectory() as td:
            report = {"subject": "thor1source", "transactions": []}
            thorchain.discover(report, td, opener=opener, max_requests=4)
            self.assertTrue(any(parse_qs(urlparse(url).query).get('address') == ['thor1source'] for url in calls))
            evidence = report["evidence"][0]
            self.assertEqual(evidence['artifact_sha256'], hashlib.sha256(Path(unquote(urlparse(evidence['locator']).path)).read_bytes()).hexdigest())

    def test_10_count_actions_envelope_required(self):
        with tempfile.TemporaryDirectory() as td:
            report = {"subject": "thor1x"}
            thorchain.discover(report, td, opener=lambda *a, **k: Response({'actions': []}) if '/v2/actions?' in a[0].full_url else (_ for _ in ()).throw(OSError()), max_requests=4)
            self.assertEqual(report["sources"][0]["status"], "unavailable")
            self.assertFalse(report["evidence"])

    def test_11_invalid_response_evidence_not_added(self):
        with tempfile.TemporaryDirectory() as td:
            report = {"subject": "thor1x"}
            thorchain.discover(report, td, opener=lambda *a, **k: Response(envelope([{}])) if '/v2/actions?' in a[0].full_url else (_ for _ in ()).throw(OSError()), max_requests=4)
            self.assertEqual(report["sources"][0]["status"], "unavailable")
            self.assertEqual(report["evidence"], [])

    def test_12_failed_source_retained(self):
        with tempfile.TemporaryDirectory() as td:
            report = {"subject": "thor1x"}
            thorchain.discover(report, td, opener=lambda *a, **k: (_ for _ in ()).throw(OSError()), max_requests=1)
            self.assertEqual(len(report["sources"]), 1)
            self.assertEqual(report["sources"][0]["status"], "unavailable")

    def test_13_health_response_is_not_parsed_as_actions(self):
        with tempfile.TemporaryDirectory() as td:
            report = {}
            thorchain.discover(report, td, opener=lambda *a, **k: Response({"healthy": True}), max_requests=1)
            self.assertEqual(report["sources"][0]["status"], "ok")
            self.assertEqual(report["protocol_actions"], [])

    def test_14_thornode_planned_and_actual_are_separate(self):
        status = {"tx": {"id": TX}, "planned_out_txs": [{"id": "plan"}], "out_txs": [], "stages": {"inbound_finalised": {"completed": True}}}
        with tempfile.TemporaryDirectory() as td:
            report = {"transactions": [{"id": TX, "txid": TX}]}
            def opener(req, timeout):
                return Response(status if "/tx/status/" in req.full_url else envelope([]))
            thorchain.discover(report, td, opener=opener, max_requests=5)
            result = report["protocol_actions"][0]["thornode_status"]
            self.assertEqual(result["planned_out_txs"], [{"id": "plan"}])
            self.assertEqual(result["out_txs"], [])
            self.assertEqual(report["protocol_actions"][0]["status"], "unknown")

    def test_15_missing_planned_output_not_completed(self):
        self.test_14_thornode_planned_and_actual_are_separate()

    def test_16_inbound_and_outbound_action_hashes_retained(self):
        row = thorchain._action(action(), "E1", "q", 0, 0)
        self.assertEqual(row["in"][0]["txID"], TX)
        self.assertEqual(row["out"][0]["txID"], TX2)

    def test_17_exact_action_link_is_observed(self):
        report = {"nodes": [{"id": TX}], "transactions": [{"id": TX, "txid": TX}],
                  "protocol_actions": [thorchain._action(action(), "E1", "q", 0, 0)], "cross_chain_links": []}
        report['evidence']=[{'id':'E1'}]
        from protocol_evidence import action_links
        action_links(report)
        self.assertEqual(report["cross_chain_links"][0]["relation"], "observed")
        self.assertEqual(cross_chain.validate_links(report), [])

    def test_18_unmatched_transfer_never_linked(self):
        report = {"nodes": [{"id": "other"}], "transactions": [{"id": "other", "txid": TX2}],
                  "protocol_actions": [thorchain._action(action(), "E1", "q", 0, 0)], "cross_chain_links": []}
        thorchain._action_links(report)
        self.assertEqual(report["cross_chain_links"], [])

    def test_19_protocol_arrays_project_independently(self):
        r = {"protocol_actions": [{"id": "a"}], "cross_chain_links": [{"id": "l"}]}
        self.assertEqual(cross_chain.graph_projection(r), r)

    def test_20_onchain_claim_is_rejected(self):
        self.assertTrue(cross_chain.validate_links({"cross_chain_links": [{"id": "l", "from": "a", "to": "b", "relation": "observed", "edge_semantics": "onchain", "evidence_ids": ["e"]}]}))

    def test_21_invalid_budget_rejected(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError): thorchain.discover({}, td, max_requests=0)

    def test_22_invalid_mode_rejected(self):
        with tempfile.TemporaryDirectory() as td, self.assertRaises(ValueError): thorchain.discover({}, td, mode="unbounded")


if __name__ == "__main__": unittest.main()
