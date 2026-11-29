"""Counterparty intelligence must not become subject screening evidence."""
import unittest
from test_integrity_v17 import real_record
from investigation_record import finalize_checks


class ProviderScopeTests(unittest.TestCase):
    def test_counterparty_only_provider_does_not_complete_subject_check(self):
        report = real_record()
        report['sources'].append({'id': 'GOPLUS-CP', 'status': 'ok', 'retrieved_at': report['reported_at']})
        report['evidence'].append({'id': 'CP', 'source_id': 'GOPLUS-CP', 'kind': 'provider_intelligence',
                                   'semantic': {'subjects': [{'object': '0x' + 'b' * 40, 'network': 'ethereum'}]}})
        finalize_checks(report)
        self.assertEqual(report['checks']['address_risk']['status'], 'NOT_PERFORMED')

    def test_null_semantic_does_not_crash_projection(self):
        report = real_record()
        report['evidence'].append({'id': 'BAD', 'kind': 'provider_intelligence', 'semantic': None})
        finalize_checks(report)
        self.assertEqual(report['checks']['address_risk']['status'], 'NOT_PERFORMED')

    def test_subject_provider_remains_in_scope(self):
        report = real_record()
        report['sources'].append({'id': 'GOPLUS', 'status': 'ok', 'retrieved_at': report['reported_at']})
        report['evidence'].append({'id': 'SUB', 'source_id': 'GOPLUS', 'kind': 'provider_intelligence',
                                   'semantic': {'subjects': [{'object': report['subject'], 'network': report['network']}]}})
        finalize_checks(report)
        self.assertEqual(report['checks']['address_risk']['status'], 'COMPLETED')
        self.assertEqual(report['checks']['address_risk']['evidence_ids'], ['SUB'])
