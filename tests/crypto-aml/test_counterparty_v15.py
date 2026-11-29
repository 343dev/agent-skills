"""Normalized counterparty evidence and bounded expansion tests."""
import json
import sys
import tempfile
import unittest
from argparse import Namespace
from pathlib import Path
from unittest.mock import patch

SCRIPTS = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from counterparties import investigate
import investigate as investigation_module


class CounterpartyV15Tests(unittest.TestCase):
    def test_malformed_ids_and_evidence_do_not_break_ranking(self):
        txs = [
            {'id': [], 'from': 's', 'to': 'p', 'asset': 'A', 'amount_raw': '5',
             'decimals': 0, 'evidence_ids': ['E1', None, 'E1']},
            {'id': [], 'from': 's', 'to': 'p', 'asset': 'B', 'amount_raw': '2',
             'decimals': 0, 'evidence_ids': 'not-a-list'},
        ]
        row = investigate(txs, subject='s')['counterparties'][0]
        self.assertEqual(row['volume_by_asset'], {'A': '5', 'B': '2'})
        self.assertEqual(row['provenance'], ['E1'])

    def test_shared_boundary_stops_expansion_without_taint(self):
        calls = []
        txs = [{'from': 's', 'to': 'vault', 'asset': 'X', 'amount_raw': '1', 'decimals': 0}]
        result = investigate(txs, subject='s', depth=3, shared_vaults=['vault'],
                             collector=lambda address, depth: calls.append(address))
        row = result['counterparties'][0]
        self.assertEqual(calls, [])
        self.assertTrue(row['stopped'])
        self.assertEqual(row['relevance'], 'shared_vault')
        self.assertNotIn('risk', row)

    def test_adaptive_expansion_respects_depth_requests_and_asset_units(self):
        rows = [{'from': 'root', 'to': 'p', 'asset': 'BTC', 'amount_raw': '100', 'decimals': 0},
                {'from': 'p', 'to': 'child', 'asset': 'USD', 'amount_raw': '1', 'decimals': 0}]
        calls = []
        def collect(address, remaining):
            calls.append((address, remaining))
            return {'transactions': rows[1:]} if address == 'p' else {'transactions': []}
        result = investigate(rows[:1], subject='root', depth=2, max_requests=1, collector=collect)
        self.assertEqual(calls, [('p', 1)])
        self.assertEqual(result['counterparties'][0]['investigation'][0]['volume_by_asset'], {'USD': '1'})
        self.assertEqual(result['collection_calls'], 1)

    def test_duplicate_ids_do_not_drop_distinct_events(self):
        rows = [
            {'id': 'event-1', 'from': 's', 'to': 'p', 'asset': 'X', 'amount_raw': '2', 'decimals': 0},
            {'id': 'event-1', 'from': 's', 'to': 'p', 'asset': 'X', 'amount_raw': '2', 'decimals': 0},
            {'id': 'event-2', 'from': 's', 'to': 'p', 'asset': 'X', 'amount_raw': '3', 'decimals': 0},
        ]
        row = investigate(rows, subject='s')['counterparties'][0]
        self.assertEqual(row['volume_by_asset'], {'X': '5'})
        self.assertEqual(row['frequency'], 2)

    def test_mocked_packet_merge_canonicalization_flows_and_validation(self):
        class FakeCollector:
            def __init__(self, directory, **kwargs): self.sources=[]
        def fake_collect(_collector, address, *_args):
            return {'address': address}
        def fake_normalize(_directory, _result):
            sender='0x'+'1'*40; recipient='0x'+'2'*40
            tx={'id':'ethereum:'+('a'*64)+':native','txid':'a'*64,'event_locator':'native',
                'chain':'ethereum','from':sender,'to':recipient,'asset':'native:ETH',
                'amount_raw':'7','decimals':18,'time':'2025-01-01T00:00:00+00:00',
                'source_id':'S1','evidence_ids':['E1'],'supporting_source_ids':['S1'],
                'confirmed':True}
            # Same observed event from a second packet must retain evidence, not add a second tx.
            return {'nodes':[{'id':sender,'address':sender,'chain':'ethereum','kind':'address'},
                             {'id':recipient,'address':recipient,'chain':'ethereum','kind':'address'}],
                    'transactions':[tx],
                    'flows':[{'id':'flow:'+tx['id'],'transaction_id':tx['id'],'from':sender,'to':recipient,
                              'source_id':'S1','evidence_ids':['E1'],'supporting_source_ids':['S1'],
                              'relation':'onchain','fund_continuity':'unknown'}],
                    'sources':[{'id':'S1','status':'ok','url':'https://example.invalid','retrieved_at':'2025-01-01T00:00:00+00:00'}],
                    'evidence':[{'id':'E1','source_id':'S1','kind':'onchain','supporting_source_ids':[]} ]}
        report={'subject':'0x'+'1'*40,'subject_node_id':'0x'+'1'*40,'network':'ethereum',
                'nodes':[{'id':'0x'+'1'*40,'address':'0x'+'1'*40,'chain':'ethereum','kind':'address'},
                         {'id':'0x'+'2'*40,'address':'0x'+'2'*40,'chain':'ethereum','kind':'address'}],
                'transactions':[{'id':'root','from':'0x'+'1'*40,'to':'0x'+'2'*40,'asset':'native:ETH','amount_raw':'1','decimals':18}],
                'flows':[],'sources':[],'evidence':[],'limitations':[]}
        with tempfile.TemporaryDirectory() as tmp, \
             patch('collection.Collector', FakeCollector), \
             patch('collection.evm_history', fake_collect), \
             patch('normalize.normalize', side_effect=fake_normalize), \
             patch('review.validate', return_value=[]), \
             patch('visual_analysis.enrich', side_effect=lambda value: value):
            root=Path(tmp)
            # Permit two mocked branches to return the same event; recursively discover peers.
            args=Namespace(network='ethereum',mode='deep',goplus=False)
            investigation_module.investigate_counterparties(report, root, args)
        result=report['counterparty_investigation']
        self.assertEqual(result['packet_adoption'],'validated', repr(result))
        self.assertEqual(len([tx for tx in report['transactions'] if tx.get('txid')=='a'*64]),1, repr(report))
        self.assertTrue(report['flows'])
        tx=next(tx for tx in report['transactions'] if tx.get('txid')=='a'*64)
        self.assertTrue(tx['evidence_ids'][0].startswith('CP'))
        self.assertEqual(tx['supporting_source_ids'],[tx['source_id']])
        self.assertTrue(all('counterparty_depth' in row for row in report['transactions'] if row.get('txid')))
        self.assertIn('remaining_questions', result['coverage'])


if __name__ == '__main__':
    unittest.main()
