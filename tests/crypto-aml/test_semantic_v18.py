"""Semantic evidence regression and bounded mutation tests."""
import copy
import unittest
from test_integrity_v17 import real_record
from investigation_record import record_check
from review import validate, validation_issues


class SemanticTests(unittest.TestCase):
    def assert_invalid(self, report, code):
        self.assertIn(code, {i['code'] for i in validation_issues(report)})
        self.assertTrue(validate(report))

    def test_ofac_cannot_complete_sof(self):
        r = real_record()
        record_check(r, 'source_of_funds', 'COMPLETED', sources=['OFAC'], evidence=['OFAC-SCREEN'])
        self.assert_invalid(r, 'EVIDENCE_INCOMPATIBLE')

    def test_wrong_checked_object(self):
        r = real_record()
        r['checks']['address_sanctions']['object'] = '0x' + 'b' * 40
        self.assert_invalid(r, 'CHECK_SUBJECT')

    def test_missing_checked_subject(self):
        r = real_record()
        r['sanctions']['checked_objects'] = ['0x' + 'b' * 40]
        self.assert_invalid(r, 'SANCTIONS_SUBJECT')

    def test_positive_without_matches(self):
        r = real_record()
        r['sanctions'].update(status='identifier_match', matches=[])
        self.assert_invalid(r, 'SANCTIONS_MATCH_REQUIRED')

    def test_incompatible_completed_checks(self):
        for kind in ('transaction_history', 'cross_chain', 'transaction'):
            with self.subTest(kind=kind):
                r = real_record()
                record_check(r, kind, 'COMPLETED', sources=['OFAC'], evidence=['OFAC-SCREEN'])
                self.assert_invalid(r, 'EVIDENCE_INCOMPATIBLE')

    def test_mutate_subject_network_and_type(self):
        for key, value, code in [('subjects', [{'object': '0x'+'b'*40, 'network': 'ethereum'}], 'EVIDENCE_SUBJECT'),
                                 ('subjects', [{'object': '0x'+'a'*40, 'network': 'polygon'}], 'EVIDENCE_SUBJECT')]:
            r = real_record()
            r['evidence'][0]['semantic'][key] = value
            self.assert_invalid(r, code)

    def test_sof_result_requires_procedure(self):
        r = real_record()
        r['source_of_funds'].update(status='substantiated', evidence_ids=['OFAC-SCREEN'])
        self.assert_invalid(r, 'SOF_STATUS')

    def test_negative_with_failed_execution(self):
        r = real_record()
        r['checks']['address_sanctions']['status'] = 'FAILED'
        r['checks']['address_sanctions']['limitations'] = ['Request failed.']
        self.assert_invalid(r, 'SANCTIONS_EXECUTION')

    def test_valid_partial_unknown(self):
        r = real_record()
        r['checks']['address_sanctions'].update(status='PARTIAL', limitations=['One regime only.'])
        self.assertEqual(validate(r), [])

    def test_not_performed_cannot_have_result(self):
        r = real_record()
        r['checks']['source_of_funds']['results'] = ['substantiated']
        self.assert_invalid(r, 'CHECK_NOT_PERFORMED')


if __name__ == '__main__':
    unittest.main()
