"""Execution-state regression tests. These use fixtures, not live data."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'))
from normalize import Normalizer


class IndexedExecutionTests(unittest.TestCase):
    def normalize(self, **status):
        normalizer = Normalizer('ethereum-mainnet')
        row = dict(hash='0x' + 'a' * 64, **{'from': '0x' + 'b' * 40},
                   to='0x' + 'c' * 40, value='42', timeStamp='1700000000',
                   contractAddress='0x' + 'd' * 40, tokenDecimal='6', **status)
        normalizer.indexed_evm(row, 'erc20',
                               {'id': 'S1', 'retrieved_at': '2026-01-01T00:00:00Z', 'sha256': 'a' * 64},
                               'https://example.invalid/raw', 0)
        return list(normalizer.transactions.values())

    def test_failed_token_rows_are_not_funds(self):
        self.assertEqual(self.normalize(isError='1'), [])
        self.assertEqual(self.normalize(txreceipt_status='0'), [])

    def test_missing_execution_status_is_not_confirmation(self):
        self.assertFalse(self.normalize()[0]['confirmed'])

    def test_success_status_retains_provider_observation(self):
        self.assertTrue(self.normalize(txreceipt_status='1')[0]['confirmed'])
        self.assertEqual(self.normalize()[0]['edge_semantics'], 'indexed_token_event')
