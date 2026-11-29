"""Evidence integrity and actual screening scope regression tests."""
import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'))
from investigation_record import new_record, finalize_checks, record_check, seal_observations
from review import validate, validation_issues
from render_report import render
from analyze import analyze


def real_record():
    report = new_record('V17', '0x' + 'a' * 40, 'ethereum', 'en')
    report['sources'] = [{'id': 'OFAC', 'origin': 'LIVE', 'url': 'https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.XML',
                          'retrieved_at': report['reported_at'], 'status': 'ok', 'coverage': 'OFAC exact identifier only.'}]
    report['evidence'] = [{'id': 'OFAC-SCREEN', 'source_id': 'OFAC', 'origin': 'LIVE', 'kind': 'screening',
                           'observed_at': report['reported_at'], 'locator': 'https://example.org/sdn.xml',
                           'observation': 'One identifier checked against the dated snapshot.'}]
    report['sanctions'].update(status='no_match_in_checked_dataset', list_as_of=report['reported_at'],
                               regimes_checked=['OFAC SDN'], evidence_ids=['OFAC-SCREEN'], checked_objects=[report['subject']])
    return finalize_checks(report)


class IntegrityTests(unittest.TestCase):
    def codes(self, report):
        return {i['code'] for i in validation_issues(report) if i['severity'] == 'ERROR'}

    def test_empty_real_builder(self):
        r = new_record('EMPTY', '0x' + 'a' * 40, 'ethereum', 'en')
        self.assertEqual(r['evidence'], [])
        self.assertEqual(r['findings'], [])
        self.assertFalse(r['transaction_assessment']['assessed'])
        self.assertEqual(validate(r), [])
        self.assertNotIn('fixture://', render(r))

    def test_sanctions_only_no_invented_low(self):
        r = analyze(real_record())
        self.assertEqual(validate(r), [])
        self.assertEqual(r['checks']['address_sanctions']['status'], 'COMPLETED')
        self.assertEqual(r['checks']['source_of_funds']['status'], 'NOT_PERFORMED')
        self.assertEqual(r['address_assessment']['risk'], 'UNKNOWN')

    def test_mixed_origin_rejected(self):
        r = real_record()
        r['evidence'][0]['origin'] = 'TEST_FIXTURE'
        self.assertIn('ORIGIN_MIXED', self.codes(r))
        with self.assertRaises(ValueError):
            render(r)

    def test_fixture_url_rejected_even_declared_live(self):
        r = real_record()
        r['sources'][0]['url'] = 'fixture://not-real'
        self.assertIn('FIXTURE_LOCATOR', self.codes(r))

    def test_synthetic_narrative_rejected(self):
        r = real_record()
        r['limitations'].append('The data is entirely synthetic.')
        self.assertIn('DEMO_NARRATIVE', self.codes(r))

    def test_missing_source(self):
        r = real_record()
        r['evidence'][0]['source_id'] = 'missing'
        self.assertIn('SOURCE_MISSING', self.codes(r))

    def test_missing_finding_evidence(self):
        r = real_record()
        r['findings'] = [{'id': 'BAD', 'epistemic': 'fact', 'category': 'sanctions', 'severity': 'HIGH', 'statement': 'Unsupported', 'evidence_ids': []}]
        self.assertIn('FINDING_EVIDENCE', self.codes(r))

    def test_invalid_timestamp(self):
        r = real_record()
        r['evidence'][0]['observed_at'] = 'yesterday'
        self.assertIn('TIME_INVALID', self.codes(r))

    def test_transaction_completion_requires_actual_transaction(self):
        r = real_record()
        record_check(r, 'transaction', 'COMPLETED', sources=['OFAC'], evidence=['OFAC-SCREEN'])
        self.assertIn('TRANSACTION_NOT_CHECKED', self.codes(r))

    def test_transaction_check_accepts_hex_case_variants_but_not_another_hash(self):
        r = real_record()
        record_check(r, 'transaction', 'COMPLETED', sources=['OFAC'], evidence=['OFAC-SCREEN'])
        r['checks']['transaction']['object'] = '0x' + 'A' * 64
        row = {'txid': '0x' + 'a' * 64, 'evidence_ids': ['OFAC-SCREEN']}
        r['transactions'] = [row]
        from integrity import diagnostics
        self.assertNotIn('TRANSACTION_NOT_CHECKED', {i['code'] for i in diagnostics(r)})
        row['txid'] = '0x' + 'b' * 64
        self.assertIn('TRANSACTION_NOT_CHECKED', {i['code'] for i in diagnostics(r)})

    def test_history_completion_requires_coverage(self):
        r = real_record()
        record_check(r, 'transaction_history', 'COMPLETED', sources=['OFAC'], evidence=['OFAC-SCREEN'])
        self.assertIn('HISTORY_INCOMPLETE', self.codes(r))

    def test_failed_lookup_not_negative(self):
        r = real_record()
        r['sources'][0]['status'] = 'unavailable'
        r['sanctions'].update(status='UNKNOWN', evidence_ids=[], regimes_checked=[], list_as_of=None)
        finalize_checks(r)
        self.assertEqual(r['checks']['address_sanctions']['status'], 'FAILED')
        self.assertTrue(any(i['severity'] == 'WARNING' for i in validation_issues(r)))

    def test_confirmed_finding_survives_unknown_sof(self):
        r = real_record()
        r['findings'] = [{'id': 'MATCH', 'epistemic': 'fact', 'severity': 'HIGH', 'category': 'sanctions',
                          'statement': 'Official identifier match requires review.', 'meaning': 'Economic source remains unknown.',
                          'evidence_ids': ['OFAC-SCREEN']}]
        page = render(analyze(r))
        self.assertIn('Official identifier match', page)
        self.assertEqual(r['source_of_funds']['status'], 'not_assessed')

    def test_recorded_http_requires_acquisition_context(self):
        r = real_record()
        r['sources'][0]['origin'] = r['evidence'][0]['origin'] = 'RECORDED_HTTP'
        self.assertIn('REPLAY_PROVENANCE', self.codes(r))

    def test_official_attribution_keeps_network_applicability(self):
        from intelligence import ofac_attributions
        r = real_record()
        r['network'] = 'polygon'
        r['sanctions']['matches'] = [{'address': r['subject'], 'checked_address': r['subject'],
            'currency_annotation': 'Digital Currency Address - ETH', 'entity_uid': '123',
            'network_applicability': 'cross_network_identifier_match'}]
        ofac_attributions(r)
        self.assertEqual(r['attribution_findings'][0]['network_applicability'], 'cross_network_identifier_match')
        self.assertEqual(r['attribution_findings'][0]['exposure_type'], 'cross_network_identifier_match')

    def test_no_demo_builder_in_live_workflow(self):
        root = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
        for script in root.glob('*.py'):
            with self.subTest(script=script.name):
                self.assertNotIn('from make_demos', script.read_text())


if __name__ == '__main__':
    unittest.main()
