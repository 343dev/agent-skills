#!/usr/bin/env python3
"""Create a synthetic THORChain report. No live transaction claim."""
import json
from pathlib import Path
from make_demos import build
from protocol_evidence import action_links
from render_report import render


def build_demo():
    report=build('cex')
    report.update(case_id='DEMO-THORCHAIN-XRP-BTC',subject='DEMO-XRP-SENDER',network='cross-chain',
                  summary='The synthetic protocol record links an XRP deposit to a BTC outbound. This mapping does not prove ownership or economic source.',
                  scope='Synthetic THORChain action, streaming metadata and exact protocol amounts. No real API swap was used.')
    report['protocol_actions']=[{'id':'demo-thor-action','protocol':'THORChain','operation':'swap','status':'success',
        'time':'2026-01-02T00:00:00Z','height':'100','evidence_ids':[report['evidence'][0]['id']],
        'in':[{'txID':'a'*64,'address':'DEMO-XRP-SENDER','coins':[{'asset':'XRP.XRP','amount_raw':'25000000000','decimals':8}]}],
        'out':[{'txID':'b'*64,'address':'DEMO-BTC-RECIPIENT','coins':[{'asset':'BTC.BTC','amount_raw':'150000','decimals':8}]}],
        'metadata':{'swap':{'liquidityFee':'100','affiliateFee':'0','streamingSwapMeta':{'count':'4','quantity':'4','interval':'1'}}}}]
    action_links(report)
    return report

if __name__=='__main__':
    directory=(Path(__file__).resolve().parents[2] / 'crypto-aml')/'examples'
    report=build_demo()
    (directory/'thorchain.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    (directory/'thorchain.html').write_text(render(report))
