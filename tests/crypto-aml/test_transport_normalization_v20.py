"""Real transport metadata must not erase the RPC collection method."""
import json
import tempfile
import unittest
from pathlib import Path
from test_collection import HTTPFixtures, HASH, XRP, xrp_row
from collection import Collector
from normalize import normalize


class TransportNormalizationTests(unittest.TestCase):
    def test_rpc_payload_survives_transport_and_normalizes_saved_payment(self):
        row = xrp_row()
        row['tx_json']['date'] = 800000000
        payload = {'method': 'tx', 'params': [{'transaction': HASH.upper(), 'api_version': 2}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            collector = Collector(root, opener=HTTPFixtures({'result': row}))
            collector.get('https://xrplcluster.com/', payload)
            self.assertEqual(collector.sources[0]['request'], payload)
            self.assertEqual(collector.sources[0]['transport_request']['method'], 'POST')
            (root / 'source.json').write_text(json.dumps({'sources': collector.sources}))
            result = normalize(root, {'command': 'xrpl-tx', 'txid': HASH.upper()})
            self.assertEqual(len(result['transactions']), 1)
            self.assertEqual(result['transactions'][0]['amount_raw'], '10')
            self.assertEqual(result['transactions'][0]['destination_tag'], 42)
