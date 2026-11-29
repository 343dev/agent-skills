"""Rebuild retained live evidence without new network requests."""
import copy
import json
import sys
import hashlib
import shutil
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml')/'scripts'))
from build_live_validation_report import build
from protocol_evidence import display_projection
from review import validate
from render_report import render


class LiveReportTests(unittest.TestCase):
    def test_native_execution_and_unconfirmed_outbound_are_separate(self):
        report = build()
        self.assertEqual(validate(report), [])
        self.assertEqual(report['address_assessment']['risk'], 'UNKNOWN')
        self.assertTrue(report['transactions'])
        self.assertTrue(all(t['chain'] == 'ethereum-mainnet' and t['confirmed'] for t in report['transactions']))
        native_btc = next(o for o in report['native_observations'] if o['id'] == 'BTC-OUTPUT')
        self.assertFalse(native_btc['confirmed'])
        self.assertFalse(native_btc['spent'])
        eth = [e for e in report['cross_chain_links'] if e.get('chain') == 'ETH']
        self.assertTrue(eth)
        self.assertEqual(eth[0]['native_confirmation_status'], 'confirmed')
        btc = [e for e in report['cross_chain_links'] if e.get('chain') == 'BTC']
        self.assertTrue(btc)
        self.assertEqual(btc[0]['native_confirmation_status'], 'unconfirmed')
        # Retained legacy observations are a diagnostic view, not production publication.
        html = render(report, mode='diagnostic')
        payload = json.loads(html.split('<script id="dataset" type="application/json">')[1].split('</script>')[0])
        ids = [n['id'] for n in payload['nodes']]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(any(e.get('native_confirmation_status') == 'unconfirmed' for e in payload['flows']))

    def test_later_confirmed_outpoint_spend_reuses_destination(self):
        report = build(latest=True)
        self.assertEqual(validate(report), [])
        self.assertEqual(report['address_assessment']['risk'], 'UNKNOWN')
        observed = next(o for o in report['native_observations'] if o['id'] == 'BTC-OUTPUT')
        self.assertTrue(observed['confirmed'] and observed['spent'])
        recipient = 'address:bitcoin-mainnet:bc1qtgk8xzjcf3n950ccmlelu9zhhpdgnc0ya0vny2'
        self.assertEqual(len([n for n in report['nodes'] if n['id'] == recipient]), 1)
        onward = [t for t in report['transactions'] if t['from'] == recipient]
        self.assertEqual(len(onward), 1)
        self.assertEqual(onward[0]['previous_outpoint'], '17d7796ed24a7aff657ea1f1bb6c7fe10d5f65de29702b9e80d97db01675b152:0')
        self.assertFalse(report['native_observation_history'][0]['confirmed'])

    def test_failed_or_wrong_receipt_cannot_create_execution_finding(self):
        import build_live_validation_report as builder
        for field, value in [('status', '0x0'), ('transactionHash', '0x'+'f'*64)]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for name in ('native-continuation', 'swap-recheck'):
                    shutil.copytree(builder.LIVE/name, root/name)
                path = root/'native-continuation/ethereum-receipt.json'
                receipt = json.loads(path.read_text())
                receipt['result'][field] = value
                body = json.dumps(receipt).encode()
                path.write_bytes(body)
                manifest_path = root/'native-continuation/manifest.json'
                manifest = json.loads(manifest_path.read_text())
                record = next(r for r in manifest['requests'] if r['artifact'].endswith('ethereum-receipt.json'))
                record['sha256'] = hashlib.sha256(body).hexdigest()
                manifest_path.write_text(json.dumps(manifest))
                with patch.object(builder, 'LIVE', root), self.assertRaisesRegex(ValueError, 'receipt must confirm'):
                    builder.build()

    def test_unconfirmed_native_reference_cannot_claim_onchain_confirmation(self):
        report = build()
        _, edges = display_projection(report, transaction_nodes=True)
        btc = [e for e in edges if e.get('chain') == 'BTC']
        reference = next(e for e in btc if e.get('edge_semantics') == 'protocol_endpoint_reference')
        self.assertFalse(reference['native_confirmation'])
        self.assertEqual(reference['relation'], 'hypothesis')


if __name__ == '__main__':
    unittest.main()
