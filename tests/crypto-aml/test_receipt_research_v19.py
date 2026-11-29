import sys
import unittest
from pathlib import Path

SCRIPTS = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from investigate import _receipt_selection


class ReceiptResearchV19Tests(unittest.TestCase):
    def test_exact_txid_selects_normalized_events_and_unique_receipt(self):
        report = {
            'nodes': [{'id': 'sender', 'kind': 'address'}, {'id': 'receiver', 'kind': 'address'},
                      {'id': 'tx-node', 'kind': 'transaction'}],
            'transactions': [
                {'id': 'wrong', 'txid': 'other', 'from': 'sender', 'to': 'receiver'},
                {'id': 'receipt', 'txid': 'ABC', 'event_locator': 'log/2',
                 'from': 'sender', 'to': 'receiver', 'amount_raw': '10'},
            ],
        }
        events, participants, recipients = _receipt_selection(report, 'abc')
        self.assertEqual([row['id'] for row in events], ['receipt'])
        self.assertEqual(participants, {'sender', 'receiver'})
        self.assertEqual(recipients, {'receiver'})

    def test_btc_transaction_node_is_not_invented_participant_or_allocation(self):
        report = {
            'nodes': [{'id': 'input', 'kind': 'address'}, {'id': 'bitcoin-tx:abc', 'kind': 'transaction'},
                      {'id': 'output', 'kind': 'address'}],
            'transactions': [
                {'id': 'vin', 'txid': 'abc', 'from': 'input', 'to': 'bitcoin-tx:abc', 'amount_raw': '7'},
                {'id': 'vout', 'txid': 'abc', 'from': 'bitcoin-tx:abc', 'to': 'output', 'amount_raw': '6'},
            ],
        }
        events, participants, recipients = _receipt_selection(report, 'abc')
        self.assertEqual([row['id'] for row in events], ['vin', 'vout'])
        self.assertEqual(participants, {'input', 'output'})
        self.assertEqual(recipients, {'output'})
        self.assertNotIn(('input', 'output'), {(row['from'], row['to']) for row in events})

    def test_missing_or_ambiguous_receipt_events_remain_explicit(self):
        report = {'nodes': [{'id': 'a', 'kind': 'address'}, {'id': 'b', 'kind': 'address'},
                            {'id': 'c', 'kind': 'address'}],
                  'transactions': [{'id': 'one', 'txid': 'tx', 'from': 'a', 'to': 'b'},
                                   {'id': 'two', 'txid': 'tx', 'from': 'a', 'to': 'c'}]}
        events, participants, recipients = _receipt_selection(report, 'tx')
        self.assertEqual(len(events), 2)
        self.assertEqual(recipients, {'b', 'c'})
        self.assertEqual(_receipt_selection(report, 'absent')[0], [])


if __name__ == '__main__':
    unittest.main()
