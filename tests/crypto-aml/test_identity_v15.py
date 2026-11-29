"""Account identity and protocol continuity regression tests. All data is synthetic."""
import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'))
from identity import canonical_address, canonicalize_report, recipient_identity
from protocol_evidence import action_links, display_projection
from test_protocol_evidence import case, endpoint


class IdentityTests(unittest.TestCase):
    def test_evm_case_and_chain_id(self):
        address = '0x' + 'aB' * 20
        self.assertEqual(canonical_address('ETH', address), canonical_address('ethereum-mainnet', address.lower(), 1))
        self.assertNotEqual(canonical_address('ethereum', address), canonical_address('base', address))
        with self.assertRaises(ValueError):
            canonical_address('ethereum', address, 8453)

    def test_utxo_networks_and_case(self):
        self.assertNotEqual(canonical_address('BTC', 'same'), canonical_address('LTC', 'same'))
        self.assertNotEqual(canonical_address('BTC', 'Base58'), canonical_address('BTC', 'base58'))
        self.assertEqual(canonical_address('BTC', 'BC1QQQQ'), canonical_address('BTC', 'bc1qqqq'))
        with self.assertRaises(ValueError):
            canonical_address('BTC', 'bc1Qqqq')

    def test_tron_hex_base58(self):
        from normalize import tron_address
        raw = '41' + '12' * 20
        self.assertEqual(canonical_address('tron', raw), canonical_address('tron-mainnet', tron_address(raw)))

    def test_tag_is_recipient_not_account(self):
        self.assertNotEqual(recipient_identity('XRP', 'rAccount', destination_tag=1), recipient_identity('XRP', 'rAccount', destination_tag=2))
        report = {'network': 'xrpl', 'nodes': [{'id': 'one', 'address': 'rAccount', 'kind': 'address', 'destination_tag': 1},
                                             {'id': 'two', 'address': 'rAccount', 'kind': 'address', 'destination_tag': 2}]}
        canonicalize_report(report)
        self.assertEqual(len(report['nodes']), 1)
        self.assertTrue(report['nodes'][0]['identity_conflicts'])

    def test_merge_provenance_conflicts_and_idempotence(self):
        address = 'bc1qqqq'
        report = {'network': 'bitcoin', 'subject': address, 'nodes': [
            {'id': 'a', 'address': address, 'kind': 'address', 'label': 'Provider A', 'source_id': 'S1', 'evidence_ids': ['E1']},
            {'id': 'b', 'address': address.upper(), 'kind': 'address', 'label': 'Provider B', 'source_id': 'S2', 'evidence_ids': ['E2']}],
            'transactions': [{'from': 'a', 'to': 'b', 'chain': 'bitcoin-mainnet'}]}
        canonicalize_report(report)
        self.assertEqual(len(report['nodes']), 1)
        node = report['nodes'][0]
        self.assertEqual(set(node['evidence_ids']), {'E1', 'E2'})
        self.assertTrue(any(x.get('label') == 'Provider B' for x in node['attribution_observations']))
        before = copy.deepcopy(report)
        canonicalize_report(report)
        self.assertEqual(before, report)

    def test_protocol_native_account_merge_and_transaction_path(self):
        report = case()
        report.update(network='bitcoin-mainnet', nodes=[{'id': 'recipient', 'kind': 'address', 'address': 'recipient'}],
                      transactions=[{'id': 't', 'txid': 'c'*64, 'from': 'recipient', 'to': 'next', 'chain': 'bitcoin-mainnet'}])
        action_links(report)
        nodes, flows = display_projection(report, transaction_nodes=True)
        dest = canonical_address('BTC', 'recipient')
        self.assertEqual(report['transactions'][0]['from'], dest)
        self.assertEqual(len([n for n in nodes if n['id'] == dest]), 1)
        action_id = report['protocol_actions'][0]['id']
        txnode = next(f['to'] for f in flows if f['from'] == action_id)
        self.assertTrue(any(f['from'] == txnode and f['to'] == dest for f in flows))
        self.assertTrue(all(f['edge_semantics'] != 'onchain' for f in flows))

    def test_multiple_actions_outbounds_and_refund(self):
        report = case()
        second = copy.deepcopy(report['protocol_actions'][0]); second['id'] = 'A2'
        second['operation'] = 'refund'
        report['protocol_actions'].append(second)
        report['protocol_actions'][0]['out'].append(endpoint('BTC', 'c'*64, 'recipient'))
        action_links(report)
        nodes, flows = display_projection(report, transaction_nodes=True)
        self.assertEqual(len([n for n in nodes if n['id'] == canonical_address('BTC', 'recipient')]), 1)
        self.assertEqual(len([n for n in nodes if n['kind'] == 'protocol_action']), 2)
        before = json.dumps(report, sort_keys=True)
        action_links(report)
        self.assertEqual(before, json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    unittest.main()
