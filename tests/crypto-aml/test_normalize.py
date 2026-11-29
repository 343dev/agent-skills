"""Exact normalization and complete CLI pipeline using captured HTTP fixtures."""
import hashlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import redirect_stdout

ROOT=Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0,str(ROOT/'scripts'))
from normalize import Normalizer, TRANSFER, tron_address, normalize, decimal_units
from prepare_report import prepare
from render_report import render
from review import validate
from test_collection import HTTPFixtures, BTC, XRP, TRON, HASH, rpc
import investigate

SOURCE={'id':'S1','retrieved_at':'2026-01-01T00:00:00Z','sha256':'a'*64}

class NormalizationTests(unittest.TestCase):
    def test_tron_address_roundtrip_checksum(self):
        self.assertEqual(tron_address('41a614f803b6fd780986a42c78ec9c7f77e6ded13c'),'TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t')
        self.assertEqual(tron_address(TRON),TRON)
        with self.assertRaises(ValueError):tron_address(TRON[:-1]+'1')
    def test_exact_issued_units(self):
        self.assertEqual(decimal_units('0.01'),('1',2))
        self.assertEqual(decimal_units('1e20'),('100000000000000000000',0))
        for bad in ('NaN','Infinity','-1','1e-1000'):
            with self.assertRaises(ValueError):decimal_units(bad)
    def test_btc_no_input_output_cartesian_allocation(self):
        n=Normalizer('bitcoin-mainnet')
        tx={'txid':HASH,'status':{'confirmed':True,'block_time':1700000000},'vin':[{'txid':'b'*64,'vout':0,'prevout':{'scriptpubkey_address':'A','value':10}},{'txid':'c'*64,'vout':1,'prevout':{'scriptpubkey_address':'B','value':20}}], 'vout':[{'scriptpubkey_address':'C','value':12},{'scriptpubkey_address':'D','value':17}]}
        n.btc(tx,SOURCE,'fixture://btc')
        self.assertEqual(len(n.transactions),4)
        for tx in n.transactions.values():self.assertTrue(tx['from'].startswith('bitcoin-tx:') or tx['to'].startswith('bitcoin-tx:'))
        self.assertEqual(n.nodes['bitcoin-tx:'+HASH]['kind'],'transaction')
    def test_erc20_nft_and_unknown_decimals(self):
        n=Normalizer('ethereum-mainnet')
        tx={'hash':'0x'+HASH,'blockHash':'0x'+'b'*64,'blockNumber':'0x1','value':'0x0'}
        log={'address':'0x'+'c'*40,'topics':['0x'+TRANSFER,'0x'+'0'*24+'a'*40,'0x'+'0'*24+'b'*40],'data':'0x'+f'{2**100:064x}','logIndex':'0x2'}
        receipt={'transactionHash':tx['hash'],'blockHash':tx['blockHash'],'status':'0x1','logs':[log,{**log,'topics':log['topics']+['0x'+'0'*64]}]}
        n.evm(tx,receipt,'2026-01-01T00:00:00Z',SOURCE,'fixture://evm',{})
        self.assertEqual(len(n.transactions),1)
        t=next(iter(n.transactions.values()));self.assertEqual(t['amount_raw'],str(2**100));self.assertIsNone(t['decimals'])
        self.assertIn('log/2',t['id'])
        receipt['status']='0x0';n2=Normalizer('ethereum-mainnet');n2.evm(tx,receipt,t['time'],SOURCE,'fixture://evm',{});self.assertFalse(n2.transactions)
    def test_trc20_approval_missing_metadata(self):
        n=Normalizer('tron-mainnet')
        row={'transaction_id':HASH,'type':'Approval','token_info':{},'value':'1'}
        n.trc20(row,SOURCE,'fixture://tron',0);self.assertFalse(n.transactions)
        row.update(type='Transfer',token_info={'address':TRON,'decimals':6},block_timestamp=1700000000000,**{'from':TRON,'to':TRON})
        n.trc20(row,SOURCE,'fixture://tron',1);self.assertEqual(len(n.transactions),1)
    def test_xrpl_partial_delivered_tag(self):
        n=Normalizer('xrpl-mainnet')
        row={'hash':HASH,'validated':True,'tx_json':{'Account':XRP,'Destination':XRP,'TransactionType':'Payment','DestinationTag':42,'DeliverMax':{'currency':'USD','issuer':XRP,'value':'1000000'},'date':800000000},'meta':{'TransactionResult':'tesSUCCESS','delivered_amount':{'currency':'USD','issuer':XRP,'value':'0.01'}}}
        n.xrpl(row,SOURCE,'fixture://xrp');tx=next(iter(n.transactions.values()))
        self.assertEqual((tx['amount_raw'],tx['decimals'],tx['destination_tag']),('1',2,42))
        row['meta']['delivered_amount']='unavailable';n2=Normalizer('xrpl-mainnet');n2.xrpl(row,SOURCE,'fixture://xrp');self.assertFalse(n2.transactions)
    def test_hash_tamper_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp);(directory/'source.json').write_text(json.dumps({'sources':[{**SOURCE,'url':'https://example.invalid','status':'ok','artifact':'raw.json'}]}));(directory/'raw.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'hash'):normalize(directory,{'command':'btc-address'})
    def test_cli_pipeline_with_actual_transfer_fixture(self):
        tx={'txid':HASH,'status':{'confirmed':True,'block_time':1700000000},'vin':[{'is_coinbase':True}],'vout':[{'scriptpubkey_address':BTC,'value':50}]}
        http=HTTPFixtures({'address':BTC,'chain_stats':{'tx_count':1},'mempool_stats':{'tx_count':0}},[tx])
        import collection
        real_run=collection.run
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/'case'
            with patch('collection.run',side_effect=lambda args:real_run(args,opener=http)),redirect_stdout(io.StringIO()):
                code=investigate.main(['--language','en','--network','bitcoin','--address',BTC,'--skip-sanctions','--skip-cross-chain','--skip-counterparties','--out',str(out)])
            self.assertEqual(code,0)
            r=json.loads((out/'investigation.json').read_text());self.assertEqual(validate(r),[])
            self.assertEqual(len(r['transactions']),1);self.assertEqual(r['address_assessment']['risk'],'UNKNOWN')
            self.assertIn(HASH,(out/'report.html').read_text());self.assertEqual(r['transactions'][0]['source_id'],'S2')
    def test_schema_type_failure(self):
        from make_demos import build
        r=build('low');r['limitations']=[{'bad':'not a human explanation'}]
        self.assertTrue(any('Schema' in error for error in validate(r)))

if __name__=='__main__':unittest.main()
