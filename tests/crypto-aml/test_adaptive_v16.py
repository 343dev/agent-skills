"""Focused adaptive counterparty prioritization and stop-reason tests."""
import sys
import unittest
from pathlib import Path

SCRIPTS = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from counterparties import investigate


class AdaptiveV16Tests(unittest.TestCase):
    def test_receipt_txid_prioritizes_branch_and_hint_requires_evidence(self):
        rows = [
            {'from': 's', 'to': 'volume', 'asset': 'X', 'amount_raw': '100', 'decimals': 0},
            {'from': 's', 'to': 'receipt', 'asset': 'X', 'amount_raw': '1', 'decimals': 0,
             'txid': 'ABC'},
        ]
        calls = []
        result = investigate(rows, subject='s', depth=2, receipt_txids=['abc'],
                             attribution_hints=[{'address': 'receipt', 'hint': 'claimed exchange',
                                                 'evidence_ids': ['E1']},
                                                {'address': 'volume', 'hint': 'unsupported'}],
                             collector=lambda address, depth: (calls.append(address) or {'transactions': []}))
        self.assertEqual(calls[0], 'receipt')
        indexed = {row['address']: row for row in result['counterparties']}
        self.assertEqual(indexed['receipt']['attribution_hints'][0]['evidence_ids'], ['E1'])
        self.assertEqual(indexed['volume']['attribution_hints'], [])
        self.assertNotIn('risk', indexed['receipt'])

    def test_child_history_obeys_receipt_time_without_continuity_claim(self):
        root = [{'from': 's', 'to': 'p', 'asset': 'X', 'amount_raw': '1', 'decimals': 0}]
        child_rows = [
            {'from': 'p', 'to': 'before', 'asset': 'X', 'amount_raw': '1', 'decimals': 0,
             'time': '2024-12-31T00:00:00Z'},
            {'from': 'p', 'to': 'after', 'asset': 'X', 'amount_raw': '1', 'decimals': 0,
             'time': '2025-01-02T00:00:00Z'},
        ]
        result = investigate(root, subject='s', depth=2, receipt_time='2025-01-01T00:00:00Z',
                             collector=lambda *_: {'transactions': child_rows})
        children = result['counterparties'][0]['investigation']
        self.assertEqual([row['address'] for row in children], ['before'])
        self.assertTrue(any('continuity' in note for note in result['limitations']))

    def test_explicit_stops_and_unexamined_links(self):
        rows = [{'from': 's', 'to': addr, 'asset': 'X', 'amount_raw': '1', 'decimals': 0}
                for addr in ('cex', 'vault', 'p', 'q')]
        result = investigate(rows, subject='s', depth=2, max_requests=0,
                             is_cex=lambda address: address == 'cex', shared_vaults=['vault'],
                             collector=lambda *_: {'transactions': []})
        stops = {row['address']: row['stop_reason'] for row in result['counterparties']}
        self.assertEqual(stops['cex'], 'cex')
        self.assertEqual(stops['vault'], 'shared_vault')
        self.assertEqual(stops['p'], 'request_limit')
        self.assertEqual(stops['q'], 'request_limit')
        self.assertEqual(result['unexamined_count'], 4)

    def test_unavailable_collection_has_reason(self):
        result = investigate([{'from': 's', 'to': 'p', 'asset': 'X', 'amount_raw': '1', 'decimals': 0}],
                             subject='s', depth=2, collector=lambda *_: None)
        self.assertEqual(result['counterparties'][0]['stop_reason'], 'collection_unavailable')


if __name__ == '__main__':
    unittest.main()
