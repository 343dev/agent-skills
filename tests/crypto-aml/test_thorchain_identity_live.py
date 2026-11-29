"""Tests for conservative Midgard action identity and reconciliation."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / "scripts"))
import thorchain

TX = "a" * 64


def row(status="pending", outbound=None):
    return {
        "id": "provider-field-is-not-an-identity",
        "actionId": "also-not-an-identity",
        "type": "swap",
        "status": status,
        "date": "123",
        "height": "4",
        "in": [{"txID": TX, "chain": "btc", "address": "bc1source",
                "coins": [{"asset": "BTC.BTC", "amount": "10"}]}],
        "out": [] if outbound is None else [outbound],
    }


def parse(value, evidence="E1"):
    return thorchain._action(value, evidence, "q", 0, 0)


class MidgardIdentityTests(unittest.TestCase):
    def test_candidate_id_ignores_mutable_fields_and_unverified_ids(self):
        first = parse(row())
        changed = row("success", {"txID": "b" * 64, "address": "thor1vault", "coins": []})
        changed["date"] = "999"
        changed["height"] = "100"
        second = parse(changed, "E2")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["identity_quality"], "inbound_candidate")

    def test_protocol_event_identity_reconciles_mutable_updates(self):
        first = thorchain._action(row(), "E1", "q", 0, 0, event_id="123", network="mainnet")
        changed = row("success", {"txID": "b" * 64, "address": "thor1vault", "coins": []})
        second = thorchain._action(changed, "E2", "q", 1, 0, event_id="123", network="mainnet")
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(first["identity_quality"], "protocol_event")
        actions = thorchain.reconcile_actions([first], [second])
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0]["status"], "success")
        self.assertEqual(len(actions[0]["out"]), 1)

    def test_zero_hash_is_not_an_inbound_reference(self):
        value = row()
        value["in"][0]["txID"] = "0" * 64
        parsed = parse(value)
        self.assertIsNone(parsed["in"][0]["txID"])
        self.assertEqual(parsed["identity_quality"], "uncertain_observation")

    def test_ambiguous_candidate_repeat_does_not_create_duplicate_ids(self):
        actions = thorchain.reconcile_actions([parse(row())], [parse(row('success'), 'E2')])
        thorchain.reconcile_actions(actions, [parse(row('success'), 'E3')])
        self.assertEqual(len(actions), 2)
        self.assertEqual(len({a['id'] for a in actions}), 2)
        self.assertTrue(all(a['reconciliation_status'] == 'ambiguous' for a in actions))

    def test_boundary_identity_promotes_only_exact_candidate_observation(self):
        candidate = parse(row())
        proven = thorchain._action(row(), 'E2', 'q', 0, 0, event_id='99')
        actions = thorchain.reconcile_actions([candidate], [proven])
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0]['identity_quality'], 'protocol_event')
        self.assertEqual(actions[0]['event_id'], '99')

    def test_exact_repeat_is_deduplicated_but_changed_candidate_is_ambiguous(self):
        first = parse(row())
        repeat = parse(row(), "E2")
        actions = thorchain.reconcile_actions([first], [repeat])
        self.assertEqual(len(actions), 1)
        self.assertEqual(set(actions[0]["evidence_ids"]), {"E1", "E2"})

        changed = parse(row("success"), "E3")
        actions = thorchain.reconcile_actions(actions, [changed])
        self.assertEqual(len(actions), 2)
        self.assertTrue(all(action["reconciliation_status"] == "ambiguous" for action in actions))
