"""Synthetic protocol execution scenarios. These are not live API fixtures."""
import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str((Path(__file__).resolve().parents[2] / 'crypto-aml')/'scripts'))
from protocol_evidence import action_links, display_projection
from cross_chain import validate_links


def endpoint(chain, txid, address, amount='100000000'):
    return {'txID':txid,'address':address,'coins':[{'asset':chain+'.'+chain,'amount_raw':amount,'decimals':8}]}


def case(source='XRP',target='BTC'):
    return {'reported_at':'2026-01-01T00:00:00Z','evidence':[{'id':'E1'},{'id':'E2'}],
            'protocol_actions':[{'id':'A1','protocol':'THORChain','operation':'swap','status':'success',
             'time':'2026-01-01T00:00:00Z','in':[endpoint(source,'a'*64,'sender')],
             'out':[endpoint(target,'b'*64,'recipient')], 'metadata':{},'evidence_ids':['E1']}],
            'cross_chain_links':[]}


class ProtocolEvidenceTests(unittest.TestCase):
    def test_single_swap(self):
        r=action_links(case());self.assertEqual(len(r['cross_chain_links']),2);self.assertEqual(validate_links(r),[])
    def test_xrp_btc(self):
        r=action_links(case());self.assertEqual([e['chain'] for e in r['cross_chain_links']],['XRP','BTC'])
    def test_btc_eth(self):
        r=action_links(case('BTC','ETH'));self.assertEqual(r['cross_chain_links'][1]['chain'],'ETH')
    def test_streaming_one_action(self):
        r=case();r['protocol_actions'][0]['metadata']={'swap':{'streamingSwapMeta':{'count':'2','quantity':'5'}}}
        n,f=display_projection(action_links(r));self.assertEqual(len([x for x in n if x['kind']=='protocol_action']),1)
        self.assertEqual(f[0]['streaming']['quantity'],'5')
    def test_multiple_outbounds(self):
        r=case();r['protocol_actions'][0]['out'].append(endpoint('BTC','c'*64,'recipient2'))
        self.assertEqual(len(action_links(r)['cross_chain_links']),3)
    def test_full_refund(self):
        r=case();r['protocol_actions'][0]['operation']='refund';r['protocol_actions'][0]['out']=[endpoint('XRP','b'*64,'sender')]
        self.assertEqual(action_links(r)['cross_chain_links'][1]['kind'],'refund')
    def test_partial_refund(self):
        r=case();r['protocol_actions'][0]['out'].append(endpoint('XRP','c'*64,'sender','250'))
        self.assertEqual([x['kind'] for x in action_links(r)['cross_chain_links']],['cross_chain_link','cross_chain_link','refund'])
    def test_pending(self):
        r=case();r['protocol_actions'][0]['out'][0]['txID']=None
        link=action_links(r)['cross_chain_links'][1];self.assertEqual(link['kind'],'pending_outbound');self.assertEqual(link['relation'],'hypothesis')
    def test_failed(self):
        r=case();r['protocol_actions'][0].update(status='failed',out=[])
        self.assertEqual(action_links(r)['protocol_actions'][0]['execution'],'failed')
    def test_missing_midgard(self):
        r=case();r['protocol_actions']=[];self.assertEqual(action_links(r)['cross_chain_links'],[])
    def test_disagreement(self):
        r=case();r['protocol_actions'].append({'id':'thor-status-'+'a'*64,'operation':'transaction_status','evidence_ids':['E2'],'thornode_status':{'out_txs':[{'id':'c'*64}],'planned_out_txs':[]}})
        a=action_links(r)['protocol_actions'][0];self.assertEqual(a['confidence'],'LOW');self.assertTrue(a['conflicts'])
    def test_delayed_indexing(self):
        r=case();r['protocol_actions'].append({'id':'thor-status-'+'a'*64,'operation':'transaction_status','evidence_ids':['E2'],'thornode_status':{'out_txs':[],'planned_out_txs':[{'to_address':'recipient'}]}})
        self.assertTrue(action_links(r)['protocol_actions'][0]['conflicts'])
    def test_large_precision(self):
        r=case();value='9'*75;r['protocol_actions'][0]['out'][0]['coins'][0]['amount_raw']=value
        self.assertEqual(action_links(r)['cross_chain_links'][1]['coins'][0]['amount_raw'],value)
    def test_vault_does_not_link_unrelated_action(self):
        r=case();r['transactions']=[{'txid':'d'*64,'to':'recipient','amount_raw':'100000000'}]
        self.assertTrue(all(x['txid']!='d'*64 for x in action_links(r)['cross_chain_links']))
    def test_missing_address_explicit_gap(self):
        r=case();r['protocol_actions'][0]['out'][0]['address']=None
        self.assertEqual(len(action_links(r)['cross_chain_links']),1)
        self.assertIn('unknown',' '.join(r['protocol_actions'][0]['limitations']))
    def test_bad_provenance(self):
        r=action_links(case());r['cross_chain_links'][0]['evidence_ids']=['fake'];self.assertTrue(validate_links(r))
    def test_planned_cannot_be_observed(self):
        r=case();r['protocol_actions'][0]['out'][0]['txID']=None;action_links(r)
        r['cross_chain_links'][1]['relation']='observed';self.assertTrue(validate_links(r))
    def test_mismatched_endpoint(self):
        r=action_links(case());r['cross_chain_links'][0]['address']='unrelated';self.assertTrue(validate_links(r))

if __name__=='__main__':unittest.main()
