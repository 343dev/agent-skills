"""Release regressions for risk, replay, documents, and archives."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.request import Request
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from analyze import analyze
from collect import OFAC_URL
from evidence_package import PackageError, unpack_zip, validate_package
from http_replay import HTTPReplay, ReplayMiss
from investigation_record import new_record
from investigate import main, screen
from intelligence import explain_findings, ofac_attributions, reconcile
from receipt_documents import review_extracts


class WorkflowTests(unittest.TestCase):
    def test_dated_official_match_only_raises_address_risk_on_exact_network(self):
        address = '0x' + 'a' * 40
        xml = f'<sdnList><publshInformation><Publish_Date>10/31/2026</Publish_Date></publshInformation><sdnEntry><uid>123</uid><lastName>Fixture</lastName><idList><id><idType>Digital Currency Address - ETH</idType><idNumber>{address}</idNumber></id></idList></sdnEntry></sdnList>'.encode()
        for network, risk in (('ethereum', 'HIGH'), ('polygon', 'UNKNOWN')):
            with self.subTest(network=network), tempfile.TemporaryDirectory() as tmp:
                report = new_record('match', address, network, 'en', origin='TEST_FIXTURE')
                report['reported_at'] = '2026-11-01T00:00:00Z'
                screen(report, Path(tmp) / 'ofac', response=(xml, {'status': 'ok', 'url': OFAC_URL,
                                                                'retrieved_at': '2026-11-01T00:00:00Z'}))
                ofac_attributions(report)
                reconcile(report)
                explain_findings(report)
                result = analyze(report)
                self.assertEqual(result['address_assessment']['risk'], risk)
                self.assertEqual(result['transaction_assessment']['risk'], 'UNKNOWN')
                self.assertTrue(result['summary_claims']['finding_ids'])
                self.assertNotEqual(result['source_of_funds']['status'], 'substantiated')

    def test_replay_rejects_unknown_requests_and_changed_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            body = b'{}\r\n'
            (root / 'response.json').write_bytes(body)
            manifest = root / 'replay.json'
            manifest.write_text(json.dumps({'responses': [{'url': 'https://example.org/data?b=1&a=2',
                'retrieved_at': '2025-01-01T00:00:00Z', 'sha256': hashlib.sha256(body).hexdigest(),
                'bytes': len(body), 'artifact': 'response.json', 'http_status': 200}]}))
            replay = HTTPReplay(manifest)
            request = Request('https://example.org/data?a=2&b=1')
            self.assertEqual(replay(request).read(), body)
            self.assertEqual(replay(request).acquisition['origin'], 'RECORDED_HTTP')
            with self.assertRaises(ReplayMiss):
                replay(Request('https://example.org/new'))
            (root / 'response.json').write_bytes(b'{}\n')
            with self.assertRaises(PackageError):
                replay(request)

    def test_saved_xrp_route_through_main_pipeline(self):
        manifest = os.environ.get('CRYPTO_AML_REPLAY_MANIFEST')
        if not manifest:
            self.skipTest('Set CRYPTO_AML_REPLAY_MANIFEST for the recorded HTTP test.')
        fixture = Path(manifest)
        self.assertTrue(fixture.is_file(), f'Replay manifest not found: {fixture}')
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'case'
            txid = 'B02510FE4EFFA36629C6119855D6B6428562C76F6969DAC623254C35422158FD'
            recipient = 'rsUhJLXbnrPFao1Akpo58Vy1tXeA6gkdUA'
            document = Path(tmp) / 'fixture.csv'
            document.write_text(f'txid,recipient,asset,amount\r\n{txid},{recipient},XRP,94.399113\r\n')
            extracts = Path(tmp) / 'extracts.json'
            extracts.write_text(json.dumps([{'file': str(document), 'network': 'xrpl', 'txid': txid,
                'recipient': recipient, 'asset': 'native:XRP', 'amount': '94.399113',
                'time': '2026-10-31T11:24:11+00:00'}]))
            self.assertEqual(main(['--network', 'xrpl', '--txid', txid,
                '--language', 'en', '--package', '--replay', str(fixture), '--out', str(out),
                '--document-extracts', str(extracts)]), 0)
            package = out / 'evidence-package'
            validate_package(package)
            report = json.loads((package / 'investigation.json').read_text())
            self.assertEqual(report['investigation']['origin'], 'RECORDED_HTTP')
            self.assertEqual({s['origin'] for s in report['sources']}, {'RECORDED_HTTP', 'USER_DOCUMENT'})
            self.assertEqual(report['document_comparisons'][0]['status'], 'consistent_fields')
            self.assertIn('not authenticated', (package / 'report.html').read_text())
            checks = report['native_protocol_checks']
            self.assertEqual([(c['chain'], c['endpoint'], c['status']) for c in checks],
                             [('XRP', 'in', 'matched'), ('BTC', 'out', 'matched')])
            self.assertTrue(checks[1]['spending_transaction_consumes_outpoint'])
            self.assertEqual(report['receipt_source_research']['economic_status'], 'unknown')

    def test_user_extracts_compare_without_upgrading_source_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / 'record.csv'
            path.write_text('withdrawal test extract\n')
            txid = 'a' * 64
            report = new_record('documents', txid, 'bitcoin-mainnet', 'en', object_type='transaction')
            address = '1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa'
            report['nodes'] = [{'id': 'destination', 'address': address}]
            report['transactions'] = [{'id': 'receipt', 'to': 'destination', 'txid': txid, 'confirmed': True,
                                      'chain': 'bitcoin-mainnet', 'asset': 'native:BTC', 'amount_raw': '1000',
                                      'decimals': 8, 'time': '2025-01-01T00:00:00Z'}]
            report['receipt_source_research'] = {'receipt_event_id': 'receipt', 'economic_status': 'unknown'}
            row = {'file': str(path), 'network': 'bitcoin', 'txid': txid, 'recipient': address,
                   'asset': 'native:BTC', 'amount': '0.00001', 'time': '2025-01-01T01:00:00+01:00'}
            review_extracts(report, [row, {**row, 'amount': '2'}], root / 'private')
            self.assertEqual([c['status'] for c in report['document_comparisons']], ['consistent_fields', 'contradictory'])
            self.assertEqual(report['receipt_source_research']['economic_status'], 'unknown')
            self.assertTrue(all(e['kind'] == 'document' and e['origin'] == 'USER_DOCUMENT' for e in report['evidence']))

    def test_archive_path_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / 'invalid.zip'
            with ZipFile(archive, 'w') as out:
                out.writestr('../outside', b'bytes')
            with self.assertRaises(PackageError):
                unpack_zip(archive, root / 'out')
            self.assertFalse((root / 'outside').exists())
