"""Regression checks for v20 evidence integration. All inputs are fixtures."""
import copy
import unittest

import test_source_of_funds as sof_tests
from source_of_funds import analyze_receipt
import test_native_tracing as native_tests
from test_native_tracing import Fixtures, report_for
from investigation_record import finalize_checks
from test_integrity_v17 import real_record


class IntegrationV20Tests(unittest.TestCase):
    def test_receipt_and_candidates_cannot_cross_networks(self):
        report = sof_tests.SourceOfFundsTests().report()
        foreign = copy.deepcopy(report['transactions'][0])
        foreign.update(id='foreign-receipt', chain='ethereum-mainnet')
        report['transactions'].append(foreign)
        foreign_inflow = copy.deepcopy(report['transactions'][-3])
        foreign_inflow.update(id='foreign-inflow', chain='ethereum-mainnet', to='sender',
                              asset='native:BTC', confirmed=True, time='2025-01-01T00:00:00Z')
        report['transactions'].append(foreign_inflow)
        result = analyze_receipt(report, 'a' * 64)
        self.assertEqual(result['receipt_event_id'], 'receipt-out')
        self.assertNotIn('foreign-inflow', result['reviewed_items'])

    def test_candidate_time_comparison_uses_timezone(self):
        report = sof_tests.SourceOfFundsTests().report()
        report['transactions'][4]['time'] = '2025-01-03T01:00:00+02:00'
        result = analyze_receipt(report, 'a' * 64)
        self.assertIn('older-inflow', result['reviewed_items'])

    def test_unknown_sanctions_is_partial_not_completed(self):
        report = real_record()
        report['sanctions']['status'] = 'UNKNOWN'
        finalize_checks(report)
        self.assertEqual(report['checks']['address_sanctions']['status'], 'PARTIAL')

    def test_derived_sof_requires_original_chain_lineage(self):
        from review import validation_issues
        report = real_record()
        derived = copy.deepcopy(report['evidence'][0])
        derived.update(id='FORGED-SOF', kind='fund_provenance', supporting_evidence_ids=['missing'])
        derived['semantic']['verification'] = 'observed_chain_provenance'
        report['evidence'].append(derived)
        self.assertIn('SOF_LINEAGE', {x['code'] for x in validation_issues(report)})

    def test_xrpl_normalized_event_matches_canonical_report(self):
        txid, address = 'A' * 64, 'rHb9CJAWyB4rj91VRWn96DkukG4bwdtyTh'
        payload = {'result': {'hash': txid, 'validated': True, 'ledger_index': 10,
            'tx_json': {'TransactionType': 'Payment', 'Account': address,
                        'Destination': 'rDestination', 'date': 800000000},
            'meta': {'TransactionResult': 'tesSUCCESS', 'delivered_amount': '1000000'}}}
        report = native_tests.NativeTracingTests().run_check(report_for('XRP', txid, address, '100000000'), Fixtures(payload))
        self.assertEqual(report['native_protocol_checks'][0]['status'], 'matched')
        self.assertTrue(report['transactions'][0]['from'].startswith('address:xrpl-mainnet:'))
        self.assertEqual(report['native_observations'][0]['chain'], 'xrpl-mainnet')
        report = native_tests.NativeTracingTests().run_check(report, Fixtures(payload))
        self.assertEqual(report['native_protocol_checks'][0]['status'], 'matched')
        self.assertEqual(len(report['transactions']), 1)
        self.assertEqual(len({s['id'] for s in report['sources']}), len(report['sources']))
