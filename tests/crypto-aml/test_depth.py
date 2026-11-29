"""Bounded adaptive collection and counterparty ranking tests."""
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import collection
from counterparties import investigate


class DepthTests(unittest.TestCase):
    def test_adaptive_budgets_are_bounded(self):
        standard = collection.adaptive_history_bounds('standard')
        deep = collection.adaptive_history_bounds('deep')
        self.assertLess(standard['max_pages'], deep['max_pages'])
        self.assertLessEqual(deep['max_requests'], 200)
        with self.assertRaises(Exception):
            collection.adaptive_history_bounds('unbounded')

    def test_collector_enforces_request_and_rate_budgets(self):
        with tempfile.TemporaryDirectory() as tmp:
            c = collection.Collector(Path(tmp), max_requests=1, min_interval=1, sleep=lambda _: None)
            c.request_count = 1
            from urllib.request import Request
            with self.assertRaisesRegex(Exception, 'Request budget'):
                c._open(Request('https://example.invalid'), timeout=25)

    def test_btc_resumes_from_cursor_without_repeating_page(self):
        class C:
            def __init__(self):
                self.urls = []
            def get(self, url):
                self.urls.append(url)
                if '/address/' in url and '/txs/' not in url:
                    return {'address': 'subject', 'chain_stats': {'tx_count': 30}, 'mempool_stats': {'tx_count': 0}}
                return []
        # Validate cursor input before any provider interaction.
        c = C()
        with self.assertRaises(Exception):
            collection.btc_address(c, 'subject', 1, cursor='invalid')
        self.assertEqual(c.urls, [])

    def test_counterparty_volume_is_separated_by_asset_and_stops_services(self):
        records = [
            {'from': 'subject', 'to': 'cex', 'asset': 'BTC', 'amount_raw': '100', 'decimals': 0,
             'time': '2025-01-01T00:00:00+00:00', 'evidence_ids': ['E1']},
            {'from': 'subject', 'to': 'cex', 'asset': 'USD', 'amount_raw': '1', 'decimals': 0,
             'time': '2025-02-01T00:00:00+00:00', 'evidence_ids': ['E2']},
            {'from': 'peer', 'to': 'subject', 'asset': 'BTC', 'amount_raw': '50', 'decimals': 0,
             'time': '2025-03-01T00:00:00+00:00', 'evidence_ids': ['E3']},
        ]
        called = []
        result = investigate(records, subject='subject', depth=2,
                             is_cex=lambda address: address == 'cex',
                             collector=lambda address, depth: (called.append((address, depth)) or {'transactions': []}))
        ranked = {item['address']: item for item in result['counterparties']}
        self.assertEqual(ranked['cex']['volume_by_asset'], {'BTC': '100', 'USD': '1'})
        self.assertEqual(ranked['cex']['volume_rank_by_asset'], {'BTC': 1, 'USD': 1})
        self.assertTrue(ranked['cex']['stopped'])
        self.assertEqual(called, [('peer', 1)])
        self.assertEqual(ranked['cex']['provenance'], ['E1', 'E2'])
        self.assertEqual(result['reviewed_count'], 1)

    def test_callbacks_obey_depth_and_request_limit(self):
        txs = [{'from': 's', 'to': f'p{i}', 'asset': 'X', 'amount_raw': '1', 'decimals': 0}
               for i in range(3)]
        called = []
        result = investigate(txs, subject='s', depth=1, max_requests=1,
                             collector=lambda address, depth: (called.append((address, depth)) or {'transactions': []}))
        self.assertEqual(len(called), 1)
        self.assertEqual(called[0][1], 0)
        self.assertEqual(result['collection_calls'], 1)
        self.assertEqual(result['reviewed_count'], 1)

    def test_asset_relative_volume_does_not_compare_raw_units_across_assets(self):
        txs = [
            {'from': 's', 'to': 'xrp-peer', 'asset': 'XRP', 'amount_raw': '100', 'decimals': 0},
            {'from': 's', 'to': 'xrp-peer-2', 'asset': 'XRP', 'amount_raw': '10', 'decimals': 0},
            {'from': 's', 'to': 'btc-peer', 'asset': 'BTC', 'amount_raw': '1', 'decimals': 0},
            {'from': 's', 'to': 'btc-peer-2', 'asset': 'BTC', 'amount_raw': '2', 'decimals': 0},
        ]
        result = investigate(txs, subject='s')
        ranks = {row['address']: row['volume_rank_by_asset'] for row in result['counterparties']}
        self.assertEqual(ranks['xrp-peer'], {'XRP': 1})
        self.assertEqual(ranks['btc-peer'], {'BTC': 2})
        self.assertAlmostEqual(result['counterparties'][0]['volume_percentile'], 1.0)

    def test_recursive_callback_is_bounded_and_failure_isolated(self):
        txs = [{'from': 's', 'to': 'p', 'asset': 'X', 'amount_raw': '1', 'decimals': 0}]
        calls = []
        def callback(address, remaining):
            calls.append((address, remaining))
            if address == 'p':
                return {'transactions': [{'from': 'p', 'to': 'child', 'asset': 'X', 'amount_raw': '1', 'decimals': 0}]}
            raise OSError('provider unavailable')
        result = investigate(txs, subject='s', depth=2, collector=callback)
        self.assertEqual(calls, [('p', 1), ('child', 0)])
        self.assertEqual(result['reviewed_count'], 1)
        self.assertEqual(result['failure_count'], 1)
        self.assertEqual(result['collection_status'], 'partial')


if __name__ == '__main__':
    unittest.main()
