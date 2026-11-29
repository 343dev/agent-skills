"""Screening scope regression: TXID is never an SDN address or a clearance."""
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0,str(ROOT/'scripts'))
from make_demos import build
from investigate import screen
from review import validate
from test_skill import XML

class ScreeningTests(unittest.TestCase):
    def test_subject_match_is_alert_not_auto_guilt_or_low(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml=Path(tmp)/'sdn.xml';xml.write_bytes(XML)
            r=build('unknown');r['subject']='0x'+'a'*40
            screen(r,Path(tmp)/'screen',xml)
            self.assertEqual(r['sanctions']['status'],'identifier_match')
            self.assertEqual(r['transaction_assessment']['risk'],'UNKNOWN')
            self.assertEqual(validate(r),[])
    def test_txid_not_screened_or_no_match_conclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml=Path(tmp)/'sdn.xml';xml.write_bytes(XML)
            r=build('unknown');r['subject']='0x'+'f'*64
            screen(r,Path(tmp)/'screen',xml)
            self.assertNotIn(r['subject'],r['sanctions']['checked_objects'])
            self.assertEqual(r['sanctions']['status'],'UNKNOWN')
    def test_counterparty_match_not_no_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            xml=Path(tmp)/'sdn.xml';xml.write_bytes(XML)
            r=build('unknown');r['subject']='0x'+'b'*40;r['nodes']=[{'id':'0x'+'a'*40,'kind':'address'}]
            screen(r,Path(tmp)/'screen',xml)
            self.assertEqual(r['sanctions']['status'],'counterparty_identifier_match')
            self.assertTrue(r['sanctions']['matches'])
            self.assertEqual(validate(r),[])
    def test_stale_cannot_clear_low(self):
        r=build('low');r['sanctions']['list_as_of']='2019-01-01T00:00:00Z'
        self.assertTrue(any('stale' in e for e in validate(r)))
        r=build('low');r['sanctions']['freshness']='unverified_local_snapshot'
        self.assertTrue(any('freshness' in e for e in validate(r)))
    def test_outage_not_no_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=build('unknown')
            with patch('collect.fetch',return_value=(None,{'url':'https://example.invalid','retrieved_at':'2026-01-01T00:00:00Z','status':'unavailable'})):
                screen(r,Path(tmp)/'screen')
            self.assertEqual(r['sanctions']['status'],'UNKNOWN');self.assertEqual(validate(r),[])

if __name__=='__main__':unittest.main()
