"""Tests for THORChain scheduling and observation reconciliation."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / "scripts"))
import thorchain

TX = "a" * 64


class Response:
    def __init__(self, value):
        self.body = json.dumps(value).encode()
    def __enter__(self): return self
    def __exit__(self, *args): return None
    def read(self, size=-1): return self.body[:size]


def action(tx=TX, status="success"):
    return {"type": "swap", "status": status, "date": "1735689600000000000", "height": "1",
            "in": [{"txID": tx, "address": "thor1source", "coins": []}],
            "out": [{"txID": "b" * 64, "address": "thor1vault", "coins": []}]}


class ThorchainV15Tests(unittest.TestCase):
    def test_logical_identity_ignores_mutable_response_fields(self):
        first = thorchain._action(action(), "E1", "q", 0, 0)
        changed = action(status="pending")
        changed["metadata"] = {"new": "field"}
        second = thorchain._action(changed, "E2", "q", 0, 0)
        self.assertEqual(first["id"], second["id"])
        self.assertNotEqual(first["observation_digest"], second["observation_digest"])

    def test_missing_inbound_reference_uses_scoped_uncertain_identity(self):
        row = action()
        row["in"] = [{"address": "thor1source", "coins": []}]
        left = thorchain._action(row, "E1", "q", 0, 0)
        right = thorchain._action(row, "E2", "q", 0, 0)
        self.assertNotEqual(left["id"], right["id"])
        self.assertEqual(left["identity_quality"], "uncertain_observation")

    def test_repeated_action_reconciles_history_and_endpoints(self):
        responses = [Response({"count": "1", "actions": [action("a" * 64, "pending")],
                               "meta": {"nextPageToken": "100", "prevPageToken": "100"}}),
                     Response({"count": "1", "actions": [action("a" * 64, "success")],
                               "meta": {"nextPageToken": "100", "prevPageToken": "100"}})]
        def opener(req, timeout):
            url = req.full_url
            if "/v2/actions?" in url and "address=" in url:
                if 'nextPageToken=' in url:
                    return Response({'actions': [], 'meta': {'nextPageToken': '', 'prevPageToken': ''}})
                return responses.pop(0)
            return Response([] if "inbound_addresses" in url or "lastblock" in url else {"healthy": True})
        with tempfile.TemporaryDirectory() as td:
            report = {"subject": "thor1source", "nodes": [{"kind": "address", "id": "thor1other"}]}
            thorchain.discover(report, td, opener=opener, max_requests=7, page_size=1)
        matches = [a for a in report["protocol_actions"] if a.get("operation") == "swap"]
        self.assertEqual(len(matches), 1)
        self.assertEqual(len(matches[0]["observation_history"]), 2)
        self.assertEqual(matches[0]["reconciliation_status"], "reconciled")
        self.assertEqual(matches[0]["status"], "success")

    def test_critical_node_query_precedes_address_work(self):
        calls = []
        def opener(req, timeout):
            calls.append(req.full_url)
            if "/lastblock" in req.full_url or "/inbound_addresses" in req.full_url:
                return Response([])
            if "/v2/actions?" in req.full_url:
                return Response({"count": "0", "actions": []})
            return Response({"healthy": True})
        with tempfile.TemporaryDirectory() as td:
            thorchain.discover({"subject": "thor1source"}, td, opener=opener, max_requests=2)
        self.assertTrue(any("/thorchain/lastblock" in call for call in calls[:2]))

    def test_budget_one_queries_subject_before_scheduler_context(self):
        calls = []
        def opener(req, timeout):
            calls.append(req.full_url)
            return Response({"count": "0", "actions": []}) if "/v2/actions?" in req.full_url else Response([])
        with tempfile.TemporaryDirectory() as td:
            report = {"subject": "thor1source"}
            thorchain.discover(report, td, opener=opener, max_requests=1)
        self.assertEqual(len(calls), 1)
        self.assertIn("address=thor1source", calls[0])

    def test_identity_uses_network_chain_and_normalized_hash_not_address(self):
        first_row = action("0x" + "a" * 64)
        first_row["in"][0].update(chain="BTC", network="mainnet")
        first = thorchain._action(first_row, "E1", "q", 0, 0)
        changed_address = action("a" * 64)
        changed_address["in"][0].update(chain="BTC", network="mainnet", address="different")
        second = thorchain._action(changed_address, "E2", "q", 0, 0)
        changed_network = action("a" * 64)
        changed_network["in"][0].update(chain="BTC", network="testnet")
        third = thorchain._action(changed_network, "E3", "q", 0, 0)
        self.assertEqual(first["id"], second["id"])
        self.assertNotEqual(first["id"], third["id"])

    def test_duplicate_identity_in_one_page_is_not_merged(self):
        duplicate = action()
        duplicate2 = action()
        duplicate2["status"] = "pending"
        def opener(req, timeout):
            return Response({"count": "2", "actions": [duplicate, duplicate2]}) if "/v2/actions?" in req.full_url else Response([])
        with tempfile.TemporaryDirectory() as td:
            report = {"subject": "thor1source"}
            thorchain.discover(report, td, opener=opener, max_requests=1)
        rows = report["protocol_actions"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(len({row["id"] for row in rows}), 2)
        self.assertEqual(rows[1]["identity_quality"], "ambiguous_page_observation")

    def test_observation_history_keeps_state_and_endpoint_refs(self):
        row = action("a" * 64)
        row["status"] = "refunded"
        row["out"] = [{"txID": "c" * 64, "address": "thor1refund", "coins": []}]
        parsed = thorchain._action(row, "E1", "q", 0, 0)
        observation = parsed["observation_history"][0]
        self.assertEqual(observation["status"], "refunded")
        self.assertIn("observed_at", observation)
        self.assertEqual(observation["source"], "midgard")
        self.assertEqual(observation["in_refs"], ['{"chain":null,"network":null,"txID":"' + "a" * 64 + '"}'])
        self.assertEqual(observation["out_refs"], ["c" * 64])

    def test_twenty_transactions_budget_twelve_and_shuffled_history(self):
        histories = [[{'txid': format(i, '064x')} for i in range(20)]]
        histories.append(list(reversed(histories[0])))
        selected = []
        for history in histories:
            calls = []
            def opener(req, timeout):
                calls.append(req.full_url)
                if '/v2/actions?' in req.full_url:
                    rows = [action()] if 'address=thor1source' in req.full_url else []
                    return Response({'count': str(len(rows)), 'actions': rows})
                if '/tx/status/' in req.full_url:
                    return Response({'tx': {}, 'out_txs': []})
                return Response([] if '/lastblock' in req.full_url or '/inbound_addresses' in req.full_url else {})
            with tempfile.TemporaryDirectory() as td:
                report = thorchain.discover({'subject': 'thor1source', 'transactions': history}, td,
                                            opener=opener, max_requests=12)
            self.assertTrue(any(a['operation'] == 'swap' for a in report['protocol_actions']))
            self.assertLessEqual(len(calls), 12)
            self.assertIn('address=thor1source', calls[2])
            selected.append(calls)
        self.assertEqual(selected[0], selected[1])

    def test_repeated_discovery_keeps_unique_evidence_and_terminal_state(self):
        state = ['pending']
        def opener(req, timeout):
            return Response({'count': '1', 'actions': [action(status=state[0])],
                             'meta': {'nextPageToken': '100', 'prevPageToken': '100'}})
        with tempfile.TemporaryDirectory() as td:
            report = {'subject': 'thor1source'}
            thorchain.discover(report, td, opener=opener, max_requests=1)
            state[0] = 'success'
            thorchain.discover(report, td, opener=opener, max_requests=1)
            state[0] = 'failed'
            thorchain.discover(report, td, opener=opener, max_requests=1)
        self.assertEqual(len(report['protocol_actions']), 1)
        self.assertEqual(len({e['id'] for e in report['evidence']}), 3)
        self.assertEqual(len(report['protocol_actions'][0]['observation_history']), 3)
        self.assertTrue(report['protocol_actions'][0]['state_conflicts'])

    def test_active_address_pagination_and_mode_budgets(self):
        for mode, expected in [('standard', 12), ('deep', 40)]:
            offsets = []
            def opener(req, timeout):
                query = parse_qs(urlparse(req.full_url).query)
                if 'address' in query:
                    offset = int(query['offset'][0]); offsets.append(offset)
                    rows = [action(format(i+1, '064x')) for i in range(offset, min(offset+50, 250))]
                    return Response({'count': '250', 'actions': rows})
                if '/tx/status/' in req.full_url:
                    return Response({'tx': {}, 'out_txs': []})
                return Response([] if '/lastblock' in req.full_url or '/inbound_addresses' in req.full_url else {})
            with tempfile.TemporaryDirectory() as td:
                report = thorchain.discover({'subject': 'thor1source'}, td, mode=mode, opener=opener)
            self.assertEqual(report['protocol_coverage']['budget'], expected)
            self.assertLessEqual(report['protocol_coverage']['requests'], expected)
            self.assertIn(0, offsets)
            self.assertGreaterEqual(len([a for a in report['protocol_actions'] if a['operation'] == 'swap']), 50)
            self.assertEqual(report['protocol_coverage']['status'], 'partial')

    def test_rate_limit_retries_preserve_budget(self):
        from unittest.mock import patch
        from urllib.error import HTTPError
        calls = []
        def opener(req, timeout):
            calls.append(req.full_url)
            raise HTTPError(req.full_url, 429, 'Rate limited', {'Retry-After': '1'}, None)
        with tempfile.TemporaryDirectory() as td, patch('thorchain.time.sleep'):
            report = thorchain.discover({'subject': 'thor1source'}, td, opener=opener, max_requests=3)
        self.assertEqual(len(calls), 3)
        self.assertEqual(report['protocol_coverage']['requests'], 3)
        self.assertEqual(report['protocol_coverage']['status'], 'partial')
        self.assertFalse(report['protocol_coverage']['mandatory_subject_lookup_completed'])

    def test_retry_attempts_count_against_budget(self):
        calls = []
        def opener(req, timeout):
            calls.append(req.full_url)
            raise OSError("offline")
        with tempfile.TemporaryDirectory() as td:
            report = thorchain.discover({}, td, opener=opener, max_requests=2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(report["protocol_coverage"]["requests"], 2)


if __name__ == "__main__":
    unittest.main()
