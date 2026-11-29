"""Repeated status and echoed cursor regression tests. No network requests."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml')/'scripts'))
import thorchain
from test_thorchain_v15 import Response, action


class ResilienceTests(unittest.TestCase):
    def test_identical_thornode_response_retains_one_version_and_all_evidence(self):
        def status(evidence, completed=False):
            return {'id': 'thor-status-'+'a'*64, 'operation': 'transaction_status',
                    'evidence_ids': [evidence], 'thornode_status': {'tx': {'id': 'a'*64},
                    'stages': {'inbound_finalised': {'completed': completed}}}}
        actions = []
        thorchain.reconcile_actions(actions, [status('E1'), status('E2'), status('E3')])
        self.assertEqual(len(actions), 1)
        self.assertEqual(len(actions[0]['status_observations']), 1)
        self.assertEqual(actions[0]['status_observations'][0]['evidence_ids'], ['E1', 'E2', 'E3'])
        thorchain.reconcile_actions(actions, [status('E4', True)])
        self.assertEqual(len(actions[0]['status_observations']), 2)
        self.assertTrue(actions[0]['thornode_status']['stages']['inbound_finalised']['completed'])

    def test_echoed_cursor_cannot_merge_distinct_action(self):
        def opener(request, timeout):
            if '/v2/actions?' not in request.full_url:
                return Response({'tx': {}} if '/tx/status/' in request.full_url else [])
            token = parse_qs(urlparse(request.full_url).query).get('nextPageToken', [''])[0]
            row = action('a'*64 if not token else 'b'*64)
            return Response({'actions': [row], 'count': '-1',
                             'meta': {'nextPageToken': '100', 'prevPageToken': '100'}})
        with tempfile.TemporaryDirectory() as directory:
            report = thorchain.discover({'subject': 'thor1source'}, directory, opener=opener,
                                         page_size=1, max_requests=12)
        actions = [a for a in report['protocol_actions'] if a['operation'] == 'swap']
        self.assertEqual(len(actions), 2)
        self.assertEqual(len([a for a in actions if a['identity_quality'] == 'protocol_event']), 1)
        self.assertTrue(any('echoed boundary' in x for x in report['protocol_coverage']['pagination_issues']))
        self.assertEqual(report['protocol_coverage']['status'], 'partial')


if __name__ == '__main__':
    unittest.main()
