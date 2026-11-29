"""Sanctions regime evidence and execution coverage regression tests."""
import unittest

from test_integrity_v17 import real_record
from review import validation_issues, validate


class SanctionsRegimeTests(unittest.TestCase):
    def report(self):
        report = real_record()
        report['sources'][0]['url'] = 'https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.XML'
        return report

    def codes(self, report):
        return {issue['code'] for issue in validation_issues(report)
                if issue['severity'] == 'ERROR'}

    def test_ofac_only_evidence_cannot_claim_eu_regime(self):
        report = self.report()
        report['sanctions']['regimes_checked'] = ['EU']

        self.assertIn('SANCTIONS_REGIME_EVIDENCE', self.codes(report))
        self.assertTrue(validate(report))

    def test_execution_coverage_must_match_reported_regimes(self):
        report = self.report()
        report['sanctions']['regimes_checked'] = ['OFAC SDN']
        report['checks']['address_sanctions']['coverage']['regimes'] = ['UK']

        self.assertIn('SANCTIONS_REGIME_COVERAGE', self.codes(report))

    def test_execution_coverage_cannot_claim_unsupported_regime(self):
        report = self.report()
        report['sanctions']['regimes_checked'] = ['OFAC SDN']
        report['checks']['address_sanctions']['coverage']['regimes'] = ['OFAC SDN', 'UK']

        self.assertIn('SANCTIONS_REGIME_COVERAGE', self.codes(report))

    def test_matching_ofac_evidence_and_coverage_remains_valid(self):
        report = self.report()
        report['sanctions']['regimes_checked'] = ['OFAC SDN']
        report['checks']['address_sanctions']['coverage']['regimes'] = ['OFAC SDN']

        self.assertEqual(validate(report), [])

    def test_each_declared_regime_needs_support(self):
        report = self.report()
        report['sanctions']['regimes_checked'] = ['OFAC SDN', 'EU']
        report['checks']['address_sanctions']['coverage']['regimes'] = ['OFAC SDN', 'EU']

        self.assertIn('SANCTIONS_REGIME_EVIDENCE', self.codes(report))

    def test_unknown_source_cannot_support_arbitrary_regime(self):
        report = self.report()
        report['sources'][0]['id'] = 'FAKE'
        report['evidence'][0]['source_id'] = 'FAKE'
        report['checks']['address_sanctions']['source_ids'] = ['FAKE']
        report['sanctions']['regimes_checked'] = ['EU']
        report['checks']['address_sanctions']['coverage']['regimes'] = ['EU']

        self.assertIn('SANCTIONS_REGIME_EVIDENCE', self.codes(report))

    def test_non_unknown_result_requires_regime(self):
        report = self.report()
        report['sanctions']['regimes_checked'] = []
        report['checks']['address_sanctions']['coverage']['regimes'] = []

        self.assertIn('SANCTIONS_REGIME_REQUIRED', self.codes(report))

    def test_transaction_screening_still_checks_regime_evidence(self):
        report = self.report()
        report['investigation']['object_type'] = 'transaction'
        report['sanctions']['regimes_checked'] = ['EU']
        report['checks']['address_sanctions']['coverage']['regimes'] = ['EU']

        self.assertIn('SANCTIONS_REGIME_EVIDENCE', self.codes(report))

    def test_source_url_must_be_official_endpoint(self):
        report = self.report()
        report['sources'][0]['url'] = 'https://attacker.example/sdn.xml'

        self.assertIn('SANCTIONS_REGIME_EVIDENCE', self.codes(report))


if __name__ == '__main__':
    unittest.main()
