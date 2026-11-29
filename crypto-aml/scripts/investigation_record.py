"""Create empty investigation records and record the checks that actually ran."""
import json
from pathlib import Path
from collect import utc_now

TYPES = ('address_sanctions', 'address_risk', 'transaction', 'transaction_history', 'source_of_funds', 'cross_chain')
STATUSES = {'NOT_PERFORMED', 'COMPLETED', 'PARTIAL', 'FAILED'}
ORIGINS = {'LIVE', 'SYNTHETIC_DEMO', 'TEST_FIXTURE', 'RECORDED_HTTP'}


def new_record(case_id, subject, network, language, *, origin='LIVE', object_type='address'):
    if origin not in ORIGINS or object_type not in ('address', 'transaction'):
        raise ValueError('Invalid investigation origin or object type.')
    root = Path(__file__).resolve().parents[1]
    report = json.loads((root / 'assets/report-template.json').read_text())
    now = utc_now()
    report.update(case_id=case_id, subject=subject, network=network, language=language,
                  content_language='en', reported_at=now, demo=origin == 'SYNTHETIC_DEMO',
                  investigation={'origin': origin, 'object_type': object_type, 'created_at': now, 'validation_version': '1.8'},
                  scope='Only the checks recorded in the screening coverage were performed.',
                  summary='Economic source and overall AML risk are UNKNOWN. No complete AML review was performed.',
                  stop_reason='Available checks are recorded. Economic source requires separate evidence.',
                  nodes=[], transactions=[], flows=[], checks={},
                  recommendations=['Verify the applicable sanctions regime and network context.',
                                   'Obtain acquisition records for the specific funds before a source-of-funds conclusion.'])
    for kind in TYPES:
        report['checks'][kind] = {'object': subject, 'network': network, 'scope': kind,
                                'status': 'NOT_PERFORMED', 'source_ids': [], 'evidence_ids': [],
                                'performed_at': None, 'coverage': {}, 'limitations': [], 'results': []}
    return report


def record_check(report, kind, status, *, sources=(), evidence=(), coverage=None, results=(), limitations=()):
    if kind not in TYPES or status not in STATUSES:
        raise ValueError('Invalid check type or status.')
    if 'checks' not in report:
        return  # Older saved investigations have no execution log. Do not invent one.
    report['checks'][kind].update(status=status, source_ids=list(sources), evidence_ids=list(evidence),
                                  performed_at=utc_now() if status != 'NOT_PERFORMED' else None,
                                  coverage=coverage or {}, results=list(results), limitations=list(limitations))


def seal_observations(report):
    """Attach declared acquisition context, never convert synthetic input into live input."""
    origin = report['investigation']['origin']
    for source in report['sources']:
        source.setdefault('origin', 'TEST_FIXTURE' if origin == 'LIVE' else origin)
        source.setdefault('scope', source.get('coverage', 'Public API request only.'))
    sources = {s['id']: s for s in report['sources']}
    for evidence in report['evidence']:
        source = sources.get(evidence.get('source_id'), {})
        evidence.setdefault('origin', source.get('origin', origin))
        evidence.setdefault('observed_at', source.get('retrieved_at'))
        evidence.setdefault('scope', source.get('scope', 'UNKNOWN'))
    return report


def finalize_checks(report):
    """Project existing acquisition evidence into check status without asserting full coverage."""
    if 'checks' not in report:
        return report
    seal_observations(report)
    sources = {s['id']: s for s in report['sources']}
    ofac = sources.get('OFAC')
    if ofac:
        if report['investigation'].get('object_type') == 'address':
            report['address_assessment'].update(assessed=True,
                rationale='Address screening only. Transaction history and economic source are separate checks; their recorded coverage may be incomplete.')
        ids = [e['id'] for e in report['evidence'] if e.get('source_id') == 'OFAC']
        for item in report['evidence']:
            if item.get('source_id') == 'OFAC' and item.get('kind') == 'screening':
                item.setdefault('semantic', {
                    'subjects': ([{'object': report['subject'], 'network': report['network']}]
                                 if report['investigation'].get('object_type') == 'transaction' else []) +
                                [{'object': obj, 'network': report['network']}
                                 for obj in report['sanctions'].get('checked_objects', [])] +
                                [{'object': match['checked_address'], 'network': match['checked_network']}
                                 for match in report['sanctions'].get('matches', []) if match.get('checked_network')],
                    'verification': 'dataset_comparison',
                    'limitations': [ofac.get('coverage', 'Exact identifiers only.')],
                    'regimes': report['sanctions'].get('regimes_checked', []),
                    'mode': 'exact_identifier'})
        screening_status = ('PARTIAL' if report['sanctions']['status'] == 'UNKNOWN' else 'COMPLETED') if ofac['status'] == 'ok' and ids else 'FAILED'
        record_check(report, 'address_sanctions', screening_status,
                     sources=['OFAC'], evidence=ids, coverage={'identifiers': report['sanctions'].get('checked_objects', []), 'regimes': ['OFAC SDN']},
                     results=[report['sanctions']['status']], limitations=[ofac.get('coverage', '')])
    from identity import canonical_address
    def subject_provider(item):
        if item.get('kind') != 'provider_intelligence':
            return False
        for obj in (item.get('semantic') or {}).get('subjects', []):
            try:
                if canonical_address(obj.get('network'), obj.get('object')) == canonical_address(report['network'], report['subject']):
                    return True
            except (TypeError, ValueError):
                continue
        return False
    # Counterparty checks remain in attribution_coverage. They cannot make the
    # subject address-risk check complete or supply subject-specific evidence.
    provider_evidence = [e for e in report['evidence'] if subject_provider(e)]
    providers = list(dict.fromkeys(e['source_id'] for e in provider_evidence
                                  if str(e.get('source_id', '')).startswith('GOPLUS')))
    if providers:
        ok = [s for s in providers if sources[s]['status'] == 'ok']
        record_check(report, 'address_risk', 'COMPLETED' if len(ok) == len(providers) else 'PARTIAL' if ok else 'FAILED',
                     sources=providers, evidence=[e['id'] for e in report['evidence'] if e.get('source_id') in providers],
                     coverage={'provider': 'GoPlus', 'checked_sources': len(providers)},
                     limitations=['Provider labels are claims, not independent proof of unlawful conduct.'])
    protocol_sources = [s['id'] for s in report['sources'] if s['id'].startswith('THOR-S')]
    if protocol_sources:
        ids = [e['id'] for e in report['evidence'] if e.get('source_id') in protocol_sources]
        record_check(report, 'cross_chain', 'PARTIAL' if ids else 'FAILED', sources=protocol_sources,
                     evidence=ids, coverage=report.get('protocol_coverage', {}),
                     limitations=['Bounded protocol discovery only. Confirmed mappings do not establish economic source or ownership.'])
    return report
