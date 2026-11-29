"""Create a fixture-only report with protocol and native-chain continuity."""
import json
from pathlib import Path
from make_thorchain_demo import build_demo
from identity import canonicalize_report
from protocol_evidence import action_links
from visual_analysis import enrich
from render_report import render


def build():
    report = build_demo()
    report.update(case_id='DEMO-V15-CONTINUITY', network='xrpl-mainnet')
    report['nodes'] = [{'id': address, 'address': address, 'chain': chain, 'label': address, 'kind': 'address'}
                       for address, chain in [('DEMO-XRP-SENDER', 'xrpl-mainnet'),
                                              ('DEMO-BTC-RECIPIENT', 'bitcoin-mainnet'),
                                              ('DEMO-BTC-NEXT', 'bitcoin-mainnet')]]
    report['nodes'].append({'id': 'bitcoin-tx:'+'c'*64, 'label': 'Synthetic BTC transaction', 'kind': 'transaction'})
    source = report['sources'][0]['id']
    evidence = report['evidence'][0]['id']
    report['transactions'] = []
    for ident, sender, target, semantic in [('input', 'DEMO-BTC-RECIPIENT', 'bitcoin-tx:'+'c'*64, 'utxo_input'),
                                          ('output', 'bitcoin-tx:'+'c'*64, 'DEMO-BTC-NEXT', 'utxo_output')]:
        report['transactions'].append({'id': 'demo-'+ident, 'txid': 'c'*64, 'from': sender, 'to': target,
            'chain': 'bitcoin-mainnet', 'asset': 'native:BTC', 'amount_raw': '140000', 'decimals': 8,
            'time': '2026-01-03T00:00:00Z', 'confirmed': True, 'source_id': source,
            'evidence_ids': [evidence], 'edge_semantics': semantic})
    report['flows'] = [{**t, 'id': 'flow:'+t['id'], 'transaction_id': t['id'],
                        'relation': 'onchain', 'fund_continuity': 'unknown'} for t in report['transactions']]
    report['findings'] = []
    report['exposures'] = []
    report['limitations'].append('FIXTURE_VERIFIED only. All identifiers and transfers in this report are synthetic. No historical swap was live verified.')
    canonicalize_report(report)
    action_links(report)
    return enrich(report)


if __name__ == '__main__':
    directory = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'examples'
    report = build()
    (directory/'continuity-v15.json').write_text(json.dumps(report, ensure_ascii=False, indent=2)+'\n')
    (directory/'continuity-v15.html').write_text(render(report))
