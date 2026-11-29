"""Offline regressions from retained live responses. These tests make no network calls."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT/'scripts'))
import thorchain
from cross_chain import validate_links
from test_thorchain_v15 import Response

SAMPLES = Path(__file__).with_name('fixtures') / 'midgard' / 'swap-recheck'


class LiveSampleTests(unittest.TestCase):
    def test_actual_streaming_eth_btc_response_through_discover(self):
        data = json.loads((SAMPLES/'actions-by-inbound-txid.json').read_text())
        row = data['actions'][0]
        report = {'subject': row['in'][0]['txID']}
        def opener(request, timeout):
            if '/v2/actions?' in request.full_url:
                return Response(data)
            if '/tx/status/' in request.full_url:
                return Response(json.loads((SAMPLES/'thornode-inbound-status.json').read_text()))
            return Response([] if '/lastblock' in request.full_url or '/inbound_addresses' in request.full_url else {})
        with tempfile.TemporaryDirectory() as directory:
            thorchain.discover(report, directory, opener=opener, max_requests=5, page_size=2)
        actions = [a for a in report['protocol_actions'] if a['operation'] == 'swap']
        self.assertEqual(len(actions), 1)
        action = actions[0]
        self.assertEqual(action['identity_quality'], 'protocol_event')
        self.assertIsNone(action['out'][0]['txID'])
        self.assertTrue(action['out'][0]['affiliate'])
        self.assertEqual(action['confidence'], 'HIGH')
        self.assertEqual(action['conflicts'], [])
        self.assertEqual(validate_links(report), [])
        self.assertTrue(report['protocol_coverage']['mandatory_subject_lookup_completed'])

    def test_independent_btc_output_matches_protocol_reference(self):
        data = json.loads((SAMPLES/'actions-by-inbound-txid.json').read_text())
        btc = next(e for e in data['actions'][0]['out'] if e['coins'][0]['asset'] == 'BTC.BTC')
        native = json.loads((SAMPLES/'blockstream-outbound-tx.json').read_text())
        self.assertEqual(native['txid'].lower(), btc['txID'].lower())
        self.assertTrue(any(o.get('scriptpubkey_address') == btc['address'] and
                            str(o['value']) == btc['coins'][0]['amount'] for o in native['vout']))

    def test_event_ids_keep_two_actions_separate_across_pages(self):
        base = json.loads((SAMPLES/'actions-by-inbound-txid.json').read_text())['actions'][0]
        def opener(request, timeout):
            if '/v2/actions?' in request.full_url:
                token = parse_qs(urlparse(request.full_url).query).get('nextPageToken', [''])[0]
                if token == '2':
                    return Response({'actions': [], 'meta': {'nextPageToken': '', 'prevPageToken': ''}})
                event = '2' if token == '1' else '1'
                return Response({'actions': [base], 'count': '-1',
                                 'meta': {'nextPageToken': event, 'prevPageToken': event}})
            return Response({'tx': {}} if '/tx/status/' in request.full_url else [])
        with tempfile.TemporaryDirectory() as directory:
            report = thorchain.discover({'subject': base['in'][0]['address']}, directory,
                                         opener=opener, page_size=1, max_requests=12)
        actions = [a for a in report['protocol_actions'] if a['operation'] == 'swap']
        self.assertEqual(len(actions), 2)
        self.assertEqual({a['event_id'] for a in actions}, {'1', '2'})

    def test_same_event_streaming_updates_preserve_one_action(self):
        raw = json.loads((SAMPLES/'actions-by-inbound-txid.json').read_text())['actions'][0]
        pending = copy.deepcopy(raw); pending['status'] = 'pending'; pending['out'] = []
        first = thorchain._action(pending, 'E1', 'q', 0, 0, event_id='123')
        complete = thorchain._action(raw, 'E2', 'q', 0, 0, event_id='123')
        extra = copy.deepcopy(raw); extra['out'].append({**raw['out'][-1], 'txID': 'f'*64})
        later = thorchain._action(extra, 'E3', 'q', 0, 0, event_id='123')
        actions = thorchain.reconcile_actions([first], [complete, later])
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0]['status'], 'success')
        self.assertEqual(len(actions[0]['observation_history']), 3)
        self.assertTrue(any(e.get('txID') == 'f'*64 for e in actions[0]['out']))


if __name__ == '__main__':
    unittest.main()
