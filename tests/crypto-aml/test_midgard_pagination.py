"""Current Midgard schema and cursor regression tests. No network requests."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
FIXTURES = Path(__file__).with_name('fixtures') / 'midgard'
sys.path.insert(0, str(ROOT / 'scripts'))
import thorchain
from test_thorchain_v15 import Response, action


class PaginationTests(unittest.TestCase):
    def discover(self, pages, *, subject='thor1source', budget=12, size=1):
        calls = []
        def opener(request, timeout):
            calls.append(request.full_url)
            query = parse_qs(urlparse(request.full_url).query)
            if '/v2/actions?' in request.full_url:
                return Response(pages(query))
            if '/tx/status/' in request.full_url:
                return Response({'tx': {}, 'out_txs': []})
            return Response([] if '/lastblock' in request.full_url or '/inbound_addresses' in request.full_url else {})
        with tempfile.TemporaryDirectory() as directory:
            report = thorchain.discover({'subject': subject}, directory, opener=opener,
                                       max_requests=budget, page_size=size)
        return report, calls

    def test_real_retained_count_minus_one(self):
        raw = json.loads((FIXTURES / 'midgard-actions.json').read_text())
        count, next_token, prev_token = thorchain._action_page(raw, 1)
        self.assertEqual(count, -1)
        self.assertEqual(next_token, raw['meta']['nextPageToken'])
        report, _ = self.discover(lambda query: raw, budget=1)
        self.assertEqual(report['sources'][0]['status'], 'ok')
        self.assertEqual(len(report['protocol_actions']), 1)
        self.assertEqual(report['protocol_coverage']['pagination']['address=thor1source']['total'], None)
        self.assertEqual(report['protocol_coverage']['status'], 'partial')

    def test_retained_live_cursor_response_omits_count(self):
        raw = json.loads((FIXTURES / 'token-pagination.json').read_text())
        self.assertNotIn('count', raw)
        count, next_token, _ = thorchain._action_page(raw, 1)
        self.assertIsNone(count)
        self.assertTrue(next_token)

    def test_count_omitted_with_tokens_and_empty_terminal_page(self):
        def pages(query):
            token = query.get('nextPageToken', [''])[0]
            if token == '100':
                return {'actions': [], 'meta': {'nextPageToken': '', 'prevPageToken': ''}}
            return {'actions': [action()], 'meta': {'nextPageToken': '100', 'prevPageToken': '100'}}
        report, calls = self.discover(pages)
        action_calls = [parse_qs(urlparse(url).query) for url in calls if '/v2/actions?' in url]
        self.assertTrue(any(query.get('nextPageToken') == ['100'] for query in action_calls))
        self.assertTrue(all('offset' not in query for query in action_calls if 'nextPageToken' in query))
        self.assertEqual(report['protocol_coverage']['pagination']['address=thor1source']['stop_reason'], 'source_window_exhausted')

    def test_repeated_token_retains_partial_evidence_without_loop(self):
        raw = {'actions': [action()], 'count': '-1', 'meta': {'nextPageToken': '10', 'prevPageToken': '10'}}
        report, calls = self.discover(lambda query: raw)
        self.assertLessEqual(len(calls), 12)
        self.assertEqual(report['protocol_coverage']['pagination']['address=thor1source']['pages'], 2)
        self.assertIn('repeated_page_token', report['protocol_coverage']['pagination']['address=thor1source']['stop_reason'])
        self.assertTrue(report['evidence'])
        self.assertEqual(report['protocol_coverage']['status'], 'partial')

    def test_txid_tokens_and_short_page_not_exhaustion(self):
        def pages(query):
            if query.get('nextPageToken') == ['3']:
                return {'actions': [], 'meta': {'nextPageToken': '', 'prevPageToken': ''}}
            return {'actions': [action()], 'meta': {'nextPageToken': '3', 'prevPageToken': '3'}}
        report, calls = self.discover(pages, subject='a'*64, size=5)
        query_calls = [parse_qs(urlparse(url).query) for url in calls if '/v2/actions?' in url]
        self.assertTrue(any(q.get('txid') == ['a'*64] and q.get('nextPageToken') == ['3'] for q in query_calls))
        self.assertEqual(report['protocol_coverage']['pagination']['txid='+'a'*64]['pages'], 2)

    def test_invalid_counts_tokens_and_limit(self):
        for count in [-2, True, '-2', 'unknown', 1.5]:
            with self.subTest(count=count), self.assertRaises(ValueError):
                thorchain._action_page({'actions': [], 'count': count}, 1)
        for token in [None, [], 'https://example.com', '-1', '9'*40]:
            with self.subTest(token=token), self.assertRaises(ValueError):
                thorchain._action_page({'actions': [], 'meta': {'nextPageToken': token, 'prevPageToken': ''}}, 1)
        with tempfile.TemporaryDirectory() as directory, self.assertRaises(ValueError):
            thorchain.discover({}, directory, page_size=51)

    def test_nonnegative_offset_envelope_remains_supported(self):
        def pages(query):
            offset = int(query.get('offset', ['0'])[0])
            return {'actions': [action(format(offset+1, '064x'))], 'count': '2'}
        report, calls = self.discover(pages)
        self.assertTrue(any('offset=1' in url for url in calls))
        self.assertEqual(report['protocol_coverage']['pagination']['address=thor1source']['pages'], 2)


if __name__ == '__main__':
    unittest.main()
