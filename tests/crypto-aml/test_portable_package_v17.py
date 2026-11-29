import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from evidence_package import PackageError, build_bundle, validate_package
from make_demos import build
from render_report import render


class PortablePackageTests(unittest.TestCase):
    def test_package_copies_hashed_evidence_and_html_has_no_local_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            raw = base / 'private' / 'response.json'
            raw.parent.mkdir()
            raw.write_text('{"result":"saved"}')
            report = build('high')
            digest = hashlib.sha256(raw.read_bytes()).hexdigest()
            report['sources'][0].update(url=raw.resolve().as_uri(), sha256=digest)
            report['evidence'][0].update(locator=raw.resolve().as_uri(), artifact_sha256=digest)
            out = base / 'bundle'
            manifest = build_bundle(report, out, base_dir=base)
            self.assertEqual(len(manifest['files']), 3)
            self.assertEqual(validate_package(out), manifest)
            saved = json.loads((out / 'investigation.json').read_text())
            self.assertTrue(saved['evidence'][0]['locator'].startswith('evidence/raw/'))
            page = (out / 'report.html').read_text()
            self.assertNotIn(str(base), page)
            self.assertNotIn(str(raw), (out / 'investigation.json').read_text())
            self.assertIn(digest[:16], page)
            self.assertIn('report.html', {entry['path'] for entry in manifest['files']})
            self.assertIn('investigation.json', {entry['path'] for entry in manifest['files']})
            self.assertIn('Sources and evidence', page)

    def test_package_rejects_hash_mismatch_before_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            raw = base / 'raw.json'
            raw.write_text('safe')
            report = build('high')
            report['evidence'][0].update(locator=raw.as_uri(), artifact_sha256='0' * 64)
            with self.assertRaises(PackageError):
                build_bundle(report, base / 'bundle', base_dir=base)
            self.assertFalse((base / 'bundle').exists())

    def test_rejects_artifact_outside_base_and_secret_response(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / 'inside'
            base.mkdir()
            outside = Path(tmp) / 'outside.json'
            outside.write_text('{"public":true}')
            report = build('high')
            report['evidence'][0].update(locator=outside.as_uri(), artifact_sha256=hashlib.sha256(outside.read_bytes()).hexdigest())
            with self.assertRaises(PackageError):
                build_bundle(report, base / 'outside-bundle', base_dir=base)
            raw = base / 'secret.json'
            raw.write_text('{"access_token":"do-not-bundle-this-secret"}')
            report['evidence'][0].update(locator=raw.as_uri(), artifact_sha256=hashlib.sha256(raw.read_bytes()).hexdigest())
            with self.assertRaises(PackageError):
                build_bundle(report, base / 'secret-bundle', base_dir=base)
            self.assertFalse((base / 'secret-bundle').exists())

    def test_manifest_rejects_traversal_and_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'manifest.json').write_text(json.dumps({'format':'crypto-aml-evidence-bundle-v1','files':[{'path':'../outside','sha256':'0'*64,'bytes':1}]}))
            with self.assertRaises(PackageError):
                validate_package(root)

    def test_validate_detects_report_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            raw = base / 'response.json'
            raw.write_text('{"safe":true}')
            report = build('high')
            digest = hashlib.sha256(raw.read_bytes()).hexdigest()
            report['sources'][0].update(url=raw.as_uri(), sha256=digest)
            report['evidence'][0].update(locator=raw.as_uri(), artifact_sha256=digest)
            bundle = base / 'bundle'
            build_bundle(report, bundle, base_dir=base)
            (bundle / 'report.html').write_text('tampered')
            with self.assertRaises(PackageError):
                validate_package(bundle)

    def test_scope_coverage_and_confirmed_sanctions_are_visible(self):
        report = build('high')
        report['checks'] = {'address_sanctions': {'status':'COMPLETED'}, 'transaction_history': {'status':'PARTIAL'}}
        report['sanctions'].update(status='identifier_match', regimes_checked=['OFAC SDN'], list_as_of='2026-01-01T00:00:00Z', evidence_ids=['E3'])
        page = render(report)
        self.assertLess(page.index('Data coverage'), page.index('Basis for the conclusion'))
        self.assertIn('Exact identifier match', page)
        self.assertIn('Completed', page)
        self.assertIn('Partial', page)


if __name__ == '__main__':
    unittest.main()
