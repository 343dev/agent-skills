"""Publication workflow tests with mocks; no live or PDF claims."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from test_integrity_v17 import real_record
from publish import publish


class PublishTests(unittest.TestCase):
    def test_invalid_report_creates_no_package(self):
        report = real_record()
        report['sanctions']['regimes_checked'] = ['EU Consolidated List']
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'bundle'
            with self.assertRaisesRegex(ValueError, 'PUBLICATION_BLOCKED'):
                publish(report, target, base_dir=Path(tmp))
            self.assertFalse(target.exists())

    def test_pdf_dependency_failure_keeps_validated_html_package(self):
        report = real_record()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'bundle'
            def bundle(*args, **kwargs):
                target.mkdir()
                return {'format': 'crypto-aml-evidence-bundle-v1', 'files': []}
            with patch('publish.build_bundle', side_effect=bundle), patch('publish.validate_package') as validate, patch.dict('sys.modules', {'playwright.sync_api': None}):
                with self.assertRaisesRegex(ValueError, 'PDF_EXPORT_FAILED'):
                    publish(report, target, base_dir=Path(tmp), pdf=True)
                validate.assert_called_once_with(target)
            self.assertTrue((target / 'manifest.json').is_file())

    def test_manifest_includes_validation_and_reproduction(self):
        report = real_record()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / 'bundle'
            def bundle(*args, **kwargs):
                target.mkdir()
                return {'format': 'crypto-aml-evidence-bundle-v1', 'files': []}
            with patch('publish.build_bundle', side_effect=bundle), patch('publish.validate_package'):
                manifest = publish(report, target, base_dir=Path(tmp))
            self.assertEqual({row['path'] for row in manifest['files']}, {'validation.json', 'REPRODUCE.md'})
            self.assertEqual(json.loads((target / 'manifest.json').read_text()), manifest)
            self.assertIn('do not authenticate', (target / 'REPRODUCE.md').read_text())
