"""Evidence-linked event selection; no risk classification or provenance allocation."""
from copy import deepcopy
from datetime import datetime


def event_time(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def enrich(report):
    """Select meaningful observed events with an explicit, non-risk methodology.

    Largest transfers are maxima within each asset and direction, with ties.
    Unknown or conflicting precision suppresses quantitative selection entirely.
    """
    result = deepcopy(report)
    transactions = result.get('transactions', [])
    subject = result.get('subject_node_id', result.get('subject'))
    nodes = {n['id']: n for n in result.get('nodes', [])}
    material = {e for f in result.get('findings', []) if f.get('severity') in ('MEDIUM', 'HIGH', 'CRITICAL') for e in f.get('evidence_ids', [])}
    events = {}
    def mark(tx, reason):
        entry = events.setdefault(tx['id'], {'id':'event:'+tx['id'], 'transaction_id':tx['id'], 'time':tx['time'], 'asset':tx['asset'], 'reasons':[], 'evidence_ids':list(tx['evidence_ids'])})
        if reason not in entry['reasons']:
            entry['reasons'].append(reason)
    for tx in transactions:
        if set(tx['evidence_ids']) & material:
            mark(tx, 'finding_link')
        if any(nodes.get(tx[k], {}).get('kind') in ('cex', 'bridge', 'service') for k in ('from', 'to')):
            mark(tx, 'service_interaction')
    assets = {tx['asset'] for tx in transactions}
    for asset in sorted(assets):
        rows = [tx for tx in transactions if tx['asset'] == asset]
        precision = {tx['decimals'] for tx in rows}
        if None in precision or len(precision) != 1 or any(tx.get('edge_semantics') in ('utxo_input', 'utxo_output') for tx in rows):
            continue
        for direction, key in (('inflow','to'), ('outflow','from')):
            candidates = [tx for tx in rows if tx[key] == subject and tx['from'] != tx['to']]
            if not candidates:
                continue
            maximum = max(int(tx['amount_raw']) for tx in candidates)
            if maximum == 0:
                continue
            for tx in candidates:
                if int(tx['amount_raw']) == maximum:
                    mark(tx, 'largest_'+direction)
    result['timeline_events'] = sorted(events.values(), key=lambda e:(event_time(e['time']),e['id']))
    result['timeline_method'] = 'asset_direction_maxima_and_evidence_links_v1'
    return result
