#!/usr/bin/env python3
"""Reproducible synthetic examples. Never query a network."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from render_report import render


def build(name):
    fixture = {'low':'low', 'high':'high', 'cex':'cex', 'unknown':'unknown', 'large':'unknown'}[name]
    report = json.loads((Path(__file__).with_name('fixtures') / f'{fixture}.json').read_text())
    report.update(language='en', content_language='en', demo=True, case_id='DEMO-'+name.upper(), subject='0x'+'a'*40, network='Ethereum · mainnet · DEMO DATA', scope='Demonstration. Only the specified receipts from January 1–3, 2026. The entire address history was not investigated.', stop_reason='The demo dataset is exhausted. No real APIs were queried.')
    summaries = {
        'low':'No material risks were detected within the receipt shown. Purchase and withdrawal were matched to documents. This is not an assessment of the entire wallet history.',
        'high':'The receipt is connected to a documented hack. The verified transfer sequence requires enhanced review; the owner has not been identified.',
        'cex':'Two addresses interacted with the same exchange. This does not prove that the user received funds from the risky sender: the exchange pools funds from many customers.',
        'unknown':'Sources are unavailable. There is insufficient data to assess risk or claim the absence of sanctions matches.',
        'large':'A large transfer history is shown. The number of operations alone proves neither risk nor lawful provenance; purchase documents are missing.'}
    report['summary']=summaries[name]
    report['transaction_assessment']['rationale']=summaries[name]
    report['address_assessment']['rationale']='The entire address history is outside the review scope.'
    report['recommendations']=['Retain the TXID and proof of purchase or receipt of funds.', 'For an exchange withdrawal, request the account statement, purchase details, and a match to the withdrawal.']
    report['limitations']=['The data is entirely synthetic. Do not use this file to make decisions about real funds.', 'Connections do not establish address ownership. Internal exchange records are unavailable.']
    report['nodes']=[]; report['transactions']=[];report['flows']=[]
    report['data_origin'] = 'SYNTHETIC_DEMO'
    for kind in ('sources', 'evidence'):
        for row in report[kind]:
            row['origin'] = 'SYNTHETIC_DEMO'
    if name=='unknown':
        return report
    if name == 'large':
        report['sources']=[{'id':'S1','url':'fixture://large','retrieved_at':report['reported_at'],'status':'ok','coverage':'220 synthetic transfers only'}]
        report['evidence']=[{'id':'E1','source_id':'S1','kind':'onchain','observation':'220 explicitly synthetic transfers; no economic provenance asserted.','locator':'fixture://large#transfers'}]
    count=220 if name=='large' else (2 if name in ('high','cex') else 1)
    labels=['Receipt source', 'Exchange · omnibus wallet' if name=='cex' else 'Intermediate address', 'Subject wallet']
    for i in range(count+1):
        report['nodes'].append({'id':f'wallet-{i}', 'label': labels[min(i,2)] if count<3 else f'Address {i}', 'kind':'cex' if name=='cex' and i==1 else 'address', 'risk':'HIGH' if name=='high' and i==0 else 'UNKNOWN'})
    for node in report['nodes']:
        if node['kind'] == 'cex' or node['risk'] == 'HIGH':
            node.update(source_id='S1', evidence_ids=['E2'])
    for i in range(count):
        tx={'id':f'TX{i+1}', 'txid':f'{i+1:064x}', 'from':f'wallet-{i}', 'to':f'wallet-{i+1}', 'chain':'ethereum-mainnet', 'asset':'native:ETH', 'symbol':'ETH', 'amount_raw':str(10**18*(i+1)), 'decimals':18, 'time':f'2026-01-02T{(i//60)%24:02}:{i%60:02}:00Z', 'source_id':'S1', 'evidence_ids':['E1'], 'confirmed':True}
        report['transactions'].append(tx)
        report['flows'].append({**tx,'id':f'FLOW{i+1}', 'transaction_id':tx['id'], 'relation':'onchain', 'service_boundary':'cex' if name=='cex' and i==1 else None, 'fund_continuity':'unknown'})
    for f in report['findings']:
        f['statement']='The receipt is connected to a documented hack in the synthetic dataset.'
        f['meaning']='Enhanced review of the specific receipt is required, without accusing the wallet owner.'
        f['severity']='HIGH'
        f['category']='stolen_funds'
    report['subject_node_id']=f'wallet-{count}'
    report['source_of_funds']['explanation']='Purchase documents are matched to the specific withdrawal.' if name=='low' else 'Economic provenance is not substantiated. The observed sequence does not replace purchase documents.'
    from visual_analysis import enrich
    return enrich(report)


def main():
    out=ROOT/'examples';out.mkdir(exist_ok=True)
    for name in ('low','high','cex','unknown','large'):
        report=build(name)
        (out/f'{name}.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        (out/f'{name}.html').write_text(render(report))

    print(out)


if __name__=='__main__':
    main()
