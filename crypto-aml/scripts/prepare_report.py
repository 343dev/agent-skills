#!/usr/bin/env python3
"""Verified artifacts → normalized observed transfers → conservative assessment."""
import argparse
import json
from pathlib import Path
from collect import utc_now
from normalize import normalize
from review import validate

ROOT = Path(__file__).resolve().parents[1]


def prepare(directory, language=None):
    directory = Path(directory)
    result = json.loads((directory / 'result.json').read_text())
    normalized = normalize(directory, result)
    from investigation_record import new_record, record_check, seal_observations
    subject = result.get('address', result.get('txid', result.get('queried_address', directory.name)))
    object_type = 'transaction' if result.get('command', '').endswith('-tx') or result.get('txid') else 'address'
    origins = {s.get('origin') for s in normalized.get('sources', [])}
    origin = 'TEST_FIXTURE' if origins == {'TEST_FIXTURE'} else 'RECORDED_HTTP' if origins == {'RECORDED_HTTP'} else 'LIVE'
    report = new_record(directory.name, subject, normalized['chain'], language, origin=origin, object_type=object_type)
    report.update(case_id=directory.name, reported_at=utc_now(),
                  subject=result.get('address', result.get('txid', result.get('queried_address', directory.name))),
                  network=normalized.pop('chain'),
                  scope='Limited history from saved source responses. Only observed executed transfers; economic provenance and owners are not established.',
                  summary='Insufficient data for a reliable assessment. Observed transfers are shown below; absence of adverse labels does not confirm low risk.',
                  stop_reason='Automatic analysis of available on-chain observations is complete. Attribution and documents are required to assess economic provenance.')
    report.update(normalized)
    report['content_language'] = 'en'
    if language:
        report['language'] = language
    history = {k: result[k] for k in ('history_status', 'block_range', 'ledger_range', 'next_cursor') if k in result}
    if isinstance(result.get('streams'), dict):
        history['streams'] = {name: {k: v for k, v in stream.items() if k != 'records'} for name, stream in result['streams'].items()}
    report['collection_coverage'] = history
    from history_coverage import history_metadata
    for source in report['sources']:
        source['history'] = history_metadata(source, result)
    report['limitations'].append('Collector coverage metadata: ' + json.dumps(history, ensure_ascii=False, default=str)[:12000])
    assessment = 'transaction_assessment' if result.get('command', '').endswith('-tx') or result.get('txid') else 'address_assessment'
    report[assessment].update(assessed=True, rationale='Transfers and their sources were checked within the available dataset. Completeness of history, applicable sanctions, and economic provenance are not yet confirmed.',
                              evidence_ids=[e['id'] for e in report['evidence'] if e['id'].startswith('N')])
    report['limitations'] += ['Sanctions screening, service attribution, and economic provenance documents require separate review.',
                              result.get('coverage', 'The source may not cover the full address history.')]
    if result.get('error'):
        report['limitations'].append(result['error'])
    report['recommendations'] = ['Retain proof of purchase or receipt of funds and match it to the specific TXID/output/log.',
                                 'Screen against applicable sanctions regimes and verify attribution of material counterparties.',
                                 'For an exchange transfer, request the customer account statement, trades, and withdrawal mapping; an omnibus exchange wallet does not establish the customer source.']
    report['source_of_funds']['explanation'] = 'Actual movements are shown, not proven earnings or asset purchases. Internal service records and acquisition documents have not been provided.'
    if report['transactions']:
        report['findings'].append({'id':'OBSERVED', 'epistemic':'fact', 'severity':'info', 'category':'unknown_sources',
                                   'statement': f"Available responses contain {len(report['transactions'])} individual transfers or UTXO edges.",
                                   'meaning':'This is the size of the observed dataset, not a percentage of traced funds or a risk assessment.',
                                   'evidence_ids': [e['id'] for e in report['evidence'] if e['id'].startswith('N')]})
    from identity import canonicalize_report
    canonicalize_report(report)
    from visual_analysis import enrich
    report = enrich(report)
    seal_observations(report)
    for item in report['evidence']:
        item['semantic'] = {'subjects': [{'object': subject, 'network': report['network']}],
                            'verification': 'observed_chain_response',
                            'limitations': ['Bounded source response. No economic provenance or ownership proof.']}
    ids = [e['id'] for e in report['evidence']]
    source_ids = [s['id'] for s in report['sources']]
    kind = 'transaction' if object_type == 'transaction' else 'transaction_history'
    status = 'PARTIAL' if report['transactions'] else 'FAILED'
    record_check(report, kind, status, sources=source_ids, evidence=ids, coverage=history,
                 limitations=['Bounded acquisition does not establish complete history or economic source.'])
    report['checks'][kind]['procedure'] = {'method': 'Normalize confirmed transfers from saved responses.',
                                          'reviewed_items': [t['id'] for t in report['transactions']]}
    errors = validate(report)
    if errors:
        raise ValueError('\n'.join(errors))
    return report


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--collection',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--language',required=True,help='Resolved BCP 47 report language.')
    a=p.parse_args()
    report=prepare(a.collection, a.language)
    with a.output.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,indent=2)
    print(a.output.resolve())


if __name__=='__main__':
    main()
