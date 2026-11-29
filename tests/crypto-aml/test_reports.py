"""Consistency, boundary, security and CLI regression tests (synthetic only)."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0,str(ROOT/'scripts'))
from make_demos import build
from render_report import render, safe_link
from review import validate, path_continuity

class ReportTests(unittest.TestCase):
    def test_all_examples(self):
        for name in ('low','high','cex','unknown','large'):
            with self.subTest(name=name):
                r=build(name)
                self.assertEqual(validate(r),[])
                doc=render(r)
                self.assertIn('DEMO DATA',doc)
                self.assertIn('<html lang="en">',doc)
                self.assertNotRegex(doc, r'[\u0400-\u04ff]')
                self.assertIn('What remains unknown',doc)
                self.assertIn('Sources and evidence',doc)
                self.assertIn('connect-src',doc)
                self.assertNotIn('<script src=',doc)
    def test_boundary_first_every_kind(self):
        edge={'txid':'x','from':'a','to':'b','chain':'eth','asset':'ETH','time':'2026-01-01T00:00:00Z','confirmed':True}
        for boundary in ('cex','custodian','bridge','mixer','pooled','unknown_service'):
            self.assertEqual(path_continuity([{**edge,'source_boundary':boundary}])['continuity'],'unknown')
    def test_target_boundary(self):
        edge={'txid':'x','from':'a','to':'b','chain':'eth','asset':'ETH','time':'2026-01-01T00:00:00Z','confirmed':True,'target_boundary':'bridge'}
        self.assertEqual(path_continuity([edge])['continuity'],'unknown')
    def test_mutations(self):
        changes=[lambda r:r['flows'][0].update(source_id='fake'),lambda r:r['flows'][0].update(transaction_id='fake'),lambda r:r['transactions'][0].update(to='fake'),lambda r:r['flows'][0].update(amount_raw='1.2'),lambda r:r['flows'][0].update(amount_decimal='1000'),lambda r:r['sanctions'].update(regimes_checked=[]),lambda r:r['sanctions'].update(list_as_of=None),lambda r:r['flows'][0].update(boundary_evidence_ids=['fake'])]
        for change in changes:
            r=build('low');change(r)
            self.assertTrue(validate(r))
            with self.assertRaises(ValueError):render(r)
    def test_low_conflicts_with_risk(self):
        r=build('low');r['findings']=[{'id':'F1','statement':'Risk','epistemic':'fact','severity':'HIGH','evidence_ids':['E1']}]
        self.assertTrue(validate(r))
    def test_hypothesis_not_established(self):
        r=build('high');r['findings'][0].update(epistemic='hypothesis',established=True)
        self.assertTrue(validate(r))
    def test_html_injection(self):
        r=build('low');attack='</script><img src=x onerror=alert(1)>'
        r['summary']=attack;r['nodes'][0]['label']=attack
        doc=render(r)
        self.assertNotIn(attack,doc)
        self.assertIn('&lt;/script&gt;',doc)
        self.assertEqual(safe_link('javascript:alert(1)','click'),'click')
        self.assertEqual(safe_link('https://key:secret@host/x','click'),'click')
    def test_exact_large_amount(self):
        from render_report import amount
        self.assertEqual(amount({'amount_raw':'123456789012345678901234567890123456789','decimals':18,'asset':'ETH'}),'123456789012345678901.234567890123456789 ETH')
    def test_secrets_rejected(self):
        for patch in ({'api_key':'secret'},{'summary':'https://example.com/?api_key=secret'},{'summary':'https://user:secret@example.com/'}):
            r=build('low');r.update(patch)
            self.assertTrue(validate(r))
    def test_collection_to_html_e2e(self):
        import collect
        import collection
        from prepare_report import prepare
        from argparse import Namespace
        from test_collection import HTTPFixtures, BTC
        with tempfile.TemporaryDirectory() as tmp:
            directory=Path(tmp)/'collection'
            http=HTTPFixtures({'address':BTC,'chain_stats':{'tx_count':0},'mempool_stats':{'tx_count':0}},[])
            self.assertEqual(collection.run(Namespace(command='btc-address',address=BTC,max_pages=1,out=directory),opener=http),0)
            r=prepare(directory, 'en')
            self.assertEqual(validate(r),[])
            self.assertEqual(r['address_assessment']['risk'],'UNKNOWN')
            self.assertIn('Insufficient data',render(r))
            self.assertTrue(r['evidence'])
    def test_cli_e2e_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            src=Path(tmp)/'report.json';out=Path(tmp)/'report.html'
            src.write_text(json.dumps(build('cex')))
            cmd=[sys.executable,str(ROOT/'scripts/render_report.py'),'--input',str(src),'--output',str(out),'--mode','diagnostic']
            self.assertEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            self.assertIn('DEMO DATA',out.read_text())
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)

if __name__=='__main__':unittest.main()
