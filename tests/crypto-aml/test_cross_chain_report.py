"""Protocol evidence must remain separate from on-chain transfers in HTML."""
import json
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0,str(ROOT/'scripts'))
from make_demos import build
from protocol_evidence import action_links
from render_report import render


def fixture():
    report=build('cex')
    report['protocol_actions']=[{'id':'thor-1','protocol':'THORChain','operation':'swap','status':'pending',
        'time':'2026-01-02T00:00:00Z','evidence_ids':[report['evidence'][0]['id']],
        'metadata':{'swap':{'streamingSwapMeta':{'count':'2','quantity':'4'}}},
        'in':[{'txID':'a'*64,'address':'xrp-source','coins':[{'asset':'XRP.XRP','amount_raw':'100000000','decimals':8}]}],
        'out':[{'txID':None,'address':'btc-destination','coins':[{'asset':'BTC.BTC','amount_raw':'20000','decimals':8}]}]}]
    return action_links(report)


class CrossChainReportTests(unittest.TestCase):
    def test_protocol_edges_and_pending(self):
        report=fixture()
        output=render(report)
        self.assertIn('connect-src &#x27;none&#x27;',output)
        payload=json.loads(output.split('<script id="dataset" type="application/json">')[1].split('</script>')[0])
        flows=[f for f in payload['flows'] if f.get('cross_chain')]
        self.assertEqual(len(flows),2)
        self.assertEqual(flows[0]['relation'],'protocol')
        self.assertEqual(flows[1]['relation'],'hypothesis')
        self.assertTrue(all(f['relation']!='onchain' for f in flows))
        self.assertEqual(flows[1]['status'],'pending')
        self.assertEqual(len([n for n in payload['nodes'] if n.get('kind')=='protocol_action']),1)

if __name__=='__main__':unittest.main()
