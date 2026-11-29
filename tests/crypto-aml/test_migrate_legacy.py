"""Safe migration and production publication gate tests."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from make_demos import build
from migrate_legacy import migrate_legacy
from render_report import PublicationGateError, publication_issues, render


class MigrationTests(unittest.TestCase):
    def test_legacy_migration_preserves_input_and_does_not_fabricate_checks(self):
        legacy = build('unknown')
        original = copy.deepcopy(legacy)
        result = migrate_legacy(legacy)
        self.assertEqual(legacy, original)
        self.assertEqual(result['report'], original)
        self.assertEqual(result['migration']['status'], 'requires_investigator_input')
        self.assertEqual(result['migration']['missing_fields'], ['investigation', 'checks'])
        self.assertNotIn('checks', result['report'])
        self.assertTrue(result['migration']['issues'])

    def test_structured_provenance_is_still_required_for_production(self):
        report = build('unknown')
        issues = publication_issues(report)
        self.assertIn('PUBLICATION_PROVENANCE_REQUIRED', {item['code'] for item in issues})
        with self.assertRaises(PublicationGateError):
            render(report, mode='production')

    def test_demo_has_an_explicit_diagnostic_escape_hatch(self):
        report = build('unknown')
        self.assertIn('DEMO DATA', render(report, mode='diagnostic'))
        with self.assertRaises(PublicationGateError):
            render(report, mode='production')


if __name__ == '__main__':
    unittest.main()
