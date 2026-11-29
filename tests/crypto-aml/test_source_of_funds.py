"""Receipt-specific source-of-funds chain research tests."""
import hashlib
import sys
import unittest
from pathlib import Path

SCRIPTS = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from source_of_funds import analyze_receipt


class SourceOfFundsTests(unittest.TestCase):
    def report(self):
        raw = b'recorded chain response'
        return {
            'subject': 'wallet-receiver', 'network': 'bitcoin-mainnet',
            'nodes': [{'id': 'wallet-receiver', 'kind': 'address'}, {'id': 'tx:receipt', 'kind': 'transaction'}],
            'transactions': [
                {'id': 'receipt-out', 'txid': 'a' * 64, 'event_locator': 'vout/0', 'from': 'sender', 'to': 'wallet-receiver',
                 'asset': 'native:BTC', 'confirmed': True, 'edge_semantics': 'utxo_output',
                 'amount_raw': '500', 'time': '2025-01-03T00:00:00Z', 'evidence_ids': ['E-RECEIPT']},
                {'id': 'receipt-in', 'txid': 'a' * 64, 'event_locator': 'vin/0', 'edge_semantics': 'utxo_input',
                 'previous_outpoint': ('b' * 64) + ':2', 'confirmed': True, 'evidence_ids': ['E-RECEIPT'],
                 'from': 'upstream', 'amount_raw': '700', 'time': '2025-01-03T00:00:00Z'},
                {'id': 'parent-out', 'txid': 'b' * 64, 'event_locator': 'vout/2', 'edge_semantics': 'utxo_output',
                 'confirmed': True, 'evidence_ids': ['E-PARENT'], 'to': 'upstream',
                 'amount_raw': '700', 'time': '2025-01-02T00:00:00Z'},
                {'id': 'parent-in', 'txid': 'b' * 64, 'event_locator': 'vin/0', 'edge_semantics': 'utxo_input',
                 'previous_outpoint': ('c' * 64) + ':1', 'confirmed': True, 'evidence_ids': ['E-PARENT']},
                {'id': 'older-inflow', 'txid': 'older', 'from': 'external', 'to': 'sender', 'asset': 'native:BTC',
                 'time': '2025-01-01T00:00:00Z', 'confirmed': True},
                {'id': 'later-inflow', 'txid': 'later', 'from': 'external', 'to': 'sender', 'asset': 'native:BTC',
                 'time': '2025-01-04T00:00:00Z', 'confirmed': True},
            ],
            'sources': [{'id': 'S', 'sha256': hashlib.sha256(raw).hexdigest(), 'url': 'https://example.test/tx'}],
            'evidence': [
                {'id': 'E-RECEIPT', 'source_id': 'S', 'kind': 'onchain', 'artifact_sha256': hashlib.sha256(raw).hexdigest()},
                {'id': 'E-PARENT', 'source_id': 'S', 'kind': 'onchain', 'artifact_sha256': hashlib.sha256(raw).hexdigest()},
            ],
            'checks': {'source_of_funds': {}}, 'source_of_funds': {},
        }

    def test_exact_receipt_ancestry_and_unknown_economic_origin(self):
        report = self.report()
        result = analyze_receipt(report, 'A' * 64)
        self.assertEqual(result['receipt_event_id'], 'receipt-out')
        self.assertEqual(result['economic_status'], 'unknown')
        self.assertEqual(result['reviewed_items'], ['receipt-out', 'receipt-in', 'parent-out', 'parent-in', 'older-inflow'])
        self.assertEqual([x['event_id'] for x in result['candidate_prior_inflows']], ['older-inflow'])
        self.assertTrue(all(x['interpretation'] == 'candidate_prior_inflow_not_fungible_continuity'
                            for x in result['candidate_prior_inflows']))
        self.assertEqual(report['checks']['source_of_funds']['results'], ['UNKNOWN'])
        self.assertFalse(report['checks']['source_of_funds']['coverage']['economic_provenance_verified'])
        self.assertEqual([x['kind'] for x in report['evidence'][:2]], ['onchain', 'onchain'])
        derived = report['evidence'][2:]
        self.assertTrue(all(x['kind'] == 'fund_provenance' for x in derived))
        self.assertTrue(all(x['semantic']['verification'] == 'observed_chain_provenance' for x in derived))
        self.assertTrue(all(x['supporting_evidence_ids'] for x in derived))
        self.assertTrue(report['checks']['source_of_funds']['performed_at'])

    def test_multiple_confirmed_outputs_require_exact_selection(self):
        report = self.report()
        report['transactions'].append({**report['transactions'][0], 'id': 'receipt-out-1',
                                       'event_locator': 'vout/1'})
        result = analyze_receipt(report, 'a' * 64)
        self.assertEqual(result['status'], 'incomplete')
        self.assertIsNone(result['receipt_event_id'])
        selected = analyze_receipt(report, 'a' * 64, selected_event='receipt-out-1')
        self.assertEqual(selected['receipt_event_id'], 'receipt-out-1')

    def test_unconfirmed_and_unhashed_evidence_is_not_integrated(self):
        report = self.report()
        report['transactions'][0]['confirmed'] = False
        result = analyze_receipt(report, 'a' * 64)
        self.assertEqual(result['status'], 'incomplete')
        report = self.report()
        report['evidence'][0]['artifact_sha256'] = 'wrong'
        result = analyze_receipt(report, 'a' * 64)
        self.assertEqual(len(result['evidence_ids']), 1)
        derived = next(e for e in report['evidence'] if e['id'] == result['evidence_ids'][0])
        self.assertEqual(derived['supporting_evidence_ids'], ['E-PARENT'])
        self.assertNotIn('E-RECEIPT', derived['supporting_evidence_ids'])

    def test_account_chain_receipts_are_selected_without_btc_outpoint_fields(self):
        for edge in ('native_transfer', 'token_event', 'delivered_payment', 'indexed_native_transfer'):
            report = self.report()
            report['network'] = 'ethereum'
            report['transactions'] = [{'id': edge, 'txid': 'account-tx', 'from': 'sender',
                'to': 'wallet-receiver', 'asset': 'token:X', 'edge_semantics': edge,
                'confirmed': True, 'time': '2025-01-03T00:00:00Z', 'evidence_ids': ['E-RECEIPT']}]
            result = analyze_receipt(report, 'account-tx')
            self.assertEqual(result['receipt_event_id'], edge, edge)
            self.assertEqual(result['economic_status'], 'unknown')
            self.assertNotIn('BTC input and output values were not allocated across transactions.', result['stopping_conditions'])

    def test_distinct_parent_outpoints_with_same_parent_tx_retain_each_branch(self):
        report = self.report()
        txid = 'b' * 64
        report['transactions'].append({'id': 'receipt-in-2', 'txid': 'a' * 64, 'event_locator': 'vin/1',
            'edge_semantics': 'utxo_input', 'previous_outpoint': txid + ':3', 'confirmed': True,
            'evidence_ids': ['E-RECEIPT'], 'from': 'second', 'amount_raw': '40', 'time': '2025-01-03T00:00:00Z'})
        report['transactions'].append({'id': 'parent-out-3', 'txid': txid, 'event_locator': 'vout/3',
            'edge_semantics': 'utxo_output', 'confirmed': True, 'evidence_ids': ['E-PARENT'],
            'to': 'second', 'amount_raw': '40', 'time': '2025-01-02T00:00:00Z'})
        result = analyze_receipt(report, 'a' * 64)
        self.assertIn('parent-out', result['reviewed_items'])
        self.assertIn('parent-out-3', result['reviewed_items'])
        self.assertEqual(result['reviewed_items'].count('parent-in'), 1)

    def test_cex_and_service_boundaries_are_explicit_stops(self):
        for kind in ('cex', 'service', 'bridge', 'protocol_boundary'):
            report = self.report()
            report['nodes'].append({'id': 'shared-endpoint', 'kind': kind})
            report['transactions'] = [
                {'id': 'receipt', 'txid': 'a' * 64, 'event_locator': 'vout/0', 'from': 'shared-endpoint',
                 'to': 'wallet-receiver', 'asset': 'native:BTC', 'edge_semantics': 'utxo_output',
                 'confirmed': True, 'evidence_ids': ['E-RECEIPT']},
                {'id': 'input', 'txid': 'a' * 64, 'event_locator': 'vin/0', 'edge_semantics': 'utxo_input',
                 'previous_outpoint': 'b' * 64 + ':0', 'confirmed': True, 'evidence_ids': ['E-RECEIPT']},
                {'id': 'prior', 'txid': 'b' * 64, 'event_locator': 'vout/0', 'to': 'shared-endpoint',
                 'edge_semantics': 'utxo_output', 'confirmed': True, 'evidence_ids': ['E-PARENT']},
                {'id': 'prior-input', 'txid': 'b' * 64, 'event_locator': 'vin/0', 'edge_semantics': 'utxo_input',
                 'previous_outpoint': 'c' * 64 + ':0', 'confirmed': True, 'evidence_ids': ['E-PARENT']},
            ]
            result = analyze_receipt(report, 'a' * 64)
            self.assertTrue(any(x.get('reason') == 'shared_or_service_boundary'
                                for x in result['unresolved_branches']), kind)
            self.assertNotIn('prior-input', result['reviewed_items'], kind)

    def test_no_receipt_is_distinct_from_unknown_completed_investigation(self):
        result = analyze_receipt(self.report(), 'missing')
        self.assertEqual(result['status'], 'incomplete')
        self.assertEqual(result['economic_status'], 'unknown')
        self.assertEqual(result['stopping_conditions'], ['No normalized event matched the exact transaction ID.'])


if __name__ == '__main__':
    unittest.main()
