"""Evidence metadata and coverage summaries. No synthetic risk score."""
from copy import deepcopy


def enrich_investigation(report):
    result = deepcopy(report)
    evidence = {e['id']: e for e in result.get('evidence', [])}
    sources = {s['id']: s for s in result.get('sources', [])}
    for finding in result.get('findings', []):
        refs = [evidence[e] for e in finding.get('evidence_ids', []) if e in evidence]
        finding.setdefault('object', result.get('subject', result['case_id']))
        finding.setdefault('exposure_type', 'observation')
        finding.setdefault('confidence', 'HIGH' if finding.get('epistemic') == 'fact' else 'LOW')
        finding.setdefault('source_ids', sorted({e['source_id'] for e in refs}))
        finding.setdefault('checked_at', max((e.get('observed_at') or sources.get(e['source_id'], {}).get('retrieved_at') or result['reported_at'] for e in refs), default=result['reported_at']))
        finding.setdefault('limitations', ['A transaction observation does not establish ownership or economic source.'])
    txs = result.get('transactions', [])
    history = result.get('collection_coverage', {})
    states = [s.get('history', {}).get('reached_end') for s in sources.values() if s.get('history')]
    counterparties = result.get('counterparty_investigation', {})
    result['data_coverage'] = {
        'period': {'from': min((t['time'] for t in txs), default=None),
                   'to': max((t['time'] for t in txs), default=None)},
        'history_status': history.get('history_status', 'source_scope_exhausted' if states and all(v is True for v in states) else 'partial_or_unknown'),
        'transaction_types': sorted({t.get('edge_semantics', t.get('asset', 'unknown')) for t in txs}),
        'available_sources': [s['id'] for s in sources.values() if s['status'] in ('ok', 'partial')],
        'unavailable_sources': [s['id'] for s in sources.values() if s['status'] not in ('ok', 'partial')],
        'counterparties_reviewed': counterparties.get('reviewed_count', 0),
        'limitations': list(result.get('limitations', [])),
        'economic_source': result.get('source_of_funds', {}).get('status', 'not_assessed'),
    }
    return result


def validate_depth(report):
    errors = []
    from review import valid_time
    sources = {s.get('id') for s in report.get('sources', [])}
    for finding in report.get('findings', []):
        if 'object' not in finding:
            continue  # Existing v1 reports remain valid.
        if not all(finding.get(k) for k in ('id', 'category', 'object', 'confidence', 'checked_at', 'exposure_type', 'limitations')):
            errors.append('A detailed finding requires object, confidence, check time, exposure and limitations.')
        if not valid_time(finding.get('checked_at')):
            errors.append('Finding check time must include a timezone.')
        if finding.get('confidence') not in ('LOW', 'MEDIUM', 'HIGH', 'NOT_ASSESSABLE'):
            errors.append('Finding confidence is invalid.')
        if not finding.get('source_ids') or any(s not in sources for s in finding.get('source_ids', [])):
            errors.append('Finding source references are invalid.')
        linked_sources = {e['source_id'] for e in report.get('evidence', []) if e['id'] in finding.get('evidence_ids', [])}
        if set(finding.get('source_ids', [])) != linked_sources:
            errors.append('Finding sources must match its evidence provenance.')
    if report.get('cross_chain_links') or report.get('protocol_actions'):
        from cross_chain import validate_links
        errors.extend(validate_links(report))
    return errors
