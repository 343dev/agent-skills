"""Qualitative policy: no hop decay, fabricated percentages or missing-data LOW."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str((Path(__file__).resolve().parents[2] / 'crypto-aml')/'scripts'))
from analyze import analyze, classify
from make_demos import build

class ClassificationTests(unittest.TestCase):
    def test_documented_low(self):
        self.assertEqual(analyze(build('low'))['transaction_assessment']['risk'],'LOW')
    def test_missing_is_unknown(self):
        self.assertEqual(analyze(build('unknown'))['transaction_assessment']['risk'],'UNKNOWN')
    def test_high_survives_sanctions_outage(self):
        r=build('high');r['findings'][0].update(assessment='transaction_assessment',corroborated=True,material=True,fund_continuity='confirmed')
        self.assertEqual(analyze(r)['transaction_assessment']['risk'],'HIGH')
    def test_cex_never_propagates_ransomware(self):
        r=build('high');r['findings'][0].update(assessment='transaction_assessment',corroborated=True,material=True,fund_continuity='unknown',unresolved_boundary='cex')
        self.assertEqual(analyze(r)['transaction_assessment']['risk'],'UNKNOWN')
    def test_dust_not_auto_critical(self):
        r=build('high');r['findings'][0].update(assessment='transaction_assessment',severity='CRITICAL',corroborated=True,material=False,fund_continuity='confirmed')
        self.assertEqual(analyze(r)['transaction_assessment']['risk'],'UNKNOWN')
    def test_medium_requires_scope(self):
        r=build('high');r['findings'][0].update(assessment='transaction_assessment',severity='MEDIUM',epistemic='probable')
        self.assertEqual(analyze(r)['transaction_assessment']['risk'],'MEDIUM')
        r['transaction_assessment']['gates']['adequate_scope']=None
        self.assertEqual(analyze(r)['transaction_assessment']['risk'],'UNKNOWN')
    def test_hypothesis_never_high(self):
        r=build('high');r['findings'][0].update(assessment='transaction_assessment',epistemic='hypothesis',corroborated=True,material=True,fund_continuity='confirmed')
        self.assertEqual(analyze(r)['transaction_assessment']['risk'],'UNKNOWN')

if __name__=='__main__':unittest.main()
