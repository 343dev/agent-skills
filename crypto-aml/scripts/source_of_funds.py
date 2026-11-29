"""Bounded receipt-specific source-of-funds chain research."""
import re
from datetime import datetime, timezone


SHARED_BOUNDARIES = {'cex', 'service', 'bridge', 'protocol_boundary', 'contract'}


def receipt_events(report, txid):
    return [t for t in report.get('transactions', []) if _confirmed(t)
            and str(t.get('txid', '')).lower() == str(txid).lower()
            and t.get('chain', report.get('network')) == report.get('network')]


def _confirmed(event):
    return event.get('confirmed') is True


def _time(event):
    try:
        value = datetime.fromisoformat(str(event.get('time', '')).replace('Z', '+00:00'))
        return value.astimezone(timezone.utc) if value.tzinfo else None
    except ValueError:
        return None


def analyze_receipt(report, txid, selected_event=None):
    """Review a confirmed receipt and bounded explicit BTC outpoint ancestry.

    This records chain research only. It does not establish economic provenance,
    ownership, or fungible continuity. The report is updated with compatible
    evidence only when the referenced source and its content hash are present.
    """
    transactions = report.get('transactions', [])
    nodes = {n.get('id'): n for n in report.get('nodes', []) if isinstance(n, dict)}
    transactions = [t for t in transactions if t.get('chain', report.get('network')) == report.get('network')]
    matches = [t for t in transactions if str(t.get('txid', '')).lower() == str(txid).lower()]
    confirmed = receipt_events(report, txid)
    if selected_event is not None:
        token = selected_event.get('id') if isinstance(selected_event, dict) else selected_event
        confirmed = [t for t in confirmed if t.get('id') == token or t.get('event_locator') == token]
    utxo_receipts = [t for t in confirmed if t.get('edge_semantics') == 'utxo_output']
    if utxo_receipts:
        outputs = utxo_receipts
    else:
        receipt_types = {'native_transfer', 'token_event', 'delivered_payment',
                         'indexed_native_transfer', 'indexed_internal_transfer',
                         'indexed_token_event', 'internal_transfer'}
        outputs = [t for t in confirmed if t.get('to') and not t.get('previous_outpoint') and
                   t.get('edge_semantics') in receipt_types]
        # Earlier normalized packets may not carry an edge type. Their directed
        # recipient transfer remains selectable, but transaction-node edges do not.
        outputs.extend(t for t in confirmed if t.get('to') and not t.get('previous_outpoint') and
                       not t.get('edge_semantics') and nodes.get(t.get('to'), {}).get('kind') not in ('transaction',))
    if selected_event is None and len(outputs) != 1:
        receipt = None
    else:
        receipt = outputs[0] if len(outputs) == 1 else None

    reviewed, unresolved, stopping = [], [], []
    candidates = []
    if not matches:
        stopping.append('No normalized event matched the exact transaction ID.')
    elif not confirmed:
        stopping.append('No confirmed event matched the requested receipt.')
    elif receipt is None:
        stopping.append('Receipt selection is ambiguous or does not identify exactly one confirmed output.')
        unresolved.extend(t.get('id') for t in confirmed if t.get('id'))
    else:
        reviewed.append(receipt.get('id'))
        asset = receipt.get('asset')
        sender = receipt.get('from')
        if nodes.get(sender, {}).get('kind') in SHARED_BOUNDARIES:
            unresolved.append({'boundary': sender, 'reason': 'shared_or_service_boundary'})
        current_txid = str(receipt.get('txid', '')).lower()
        by_txid = {}
        for tx in transactions:
            by_txid.setdefault(str(tx.get('txid', '')).lower(), []).append(tx)
        frontier = [t for t in by_txid[current_txid] if t.get('edge_semantics') == 'utxo_input' and _confirmed(t)]
        reviewed.extend(t.get('id') for t in frontier if t.get('id'))
        if not frontier and receipt.get('edge_semantics') == 'utxo_output':
            unresolved.append({'txid': current_txid, 'reason': 'receipt_inputs_not_available'})
        visited = set()
        expanded_transactions = {current_txid}
        from collections import deque
        frontier = deque(frontier)
        while frontier:
            current = frontier.popleft()
            outpoint = current.get('previous_outpoint')
            if not outpoint:
                if current.get('edge_semantics') == 'utxo_input':
                    unresolved.append({'event_id': current.get('id'), 'reason': 'missing_previous_outpoint'})
                continue
            match = re.fullmatch(r'([0-9a-fA-F]{64}):([0-9]+)', str(outpoint))
            if not match:
                unresolved.append({'event_id': current.get('id'), 'outpoint': outpoint, 'reason': 'invalid_outpoint'})
                continue
            parent, vout = match.group(1).lower(), int(match.group(2))
            outpoint_key = (parent, vout)
            if outpoint_key in visited:
                stopping.append('Repeated outpoint stopped ancestry traversal.')
                continue
            visited.add(outpoint_key)
            prior = [t for t in by_txid.get(parent, []) if t.get('event_locator') == 'vout/' + str(vout)
                     and t.get('edge_semantics') == 'utxo_output' and _confirmed(t)
                     and t.get('to') == current.get('from') and t.get('amount_raw') == current.get('amount_raw')
                     and _time(t) is not None and _time(current) is not None and _time(t) <= _time(current)]
            if len(prior) == 1:
                output = prior[0]
                reviewed.append(output.get('id'))
                endpoint = output.get('to')
                boundary = nodes.get(endpoint, {}).get('kind') in SHARED_BOUNDARIES
                if boundary:
                    unresolved.append({'outpoint': outpoint, 'boundary': endpoint,
                                       'reason': 'shared_or_service_boundary'})
                    continue
                if parent not in expanded_transactions:
                    expanded_transactions.add(parent)
                    ins = [t for t in by_txid[parent] if t.get('edge_semantics') == 'utxo_input' and _confirmed(t)]
                    if ins:
                        for item in ins:
                            if item.get('id') not in reviewed:
                                reviewed.append(item.get('id'))
                                frontier.append(item)
                    else:
                        unresolved.append({'outpoint': outpoint, 'reason': 'parent_inputs_not_available'})
            else:
                unresolved.append({'outpoint': outpoint, 'reason': 'prior_output_missing_or_ambiguous'})
        sender_boundary = nodes.get(sender, {}).get('kind') in SHARED_BOUNDARIES
        for item in transactions:
            if (not sender_boundary and item.get('to') == receipt.get('from') and item.get('asset') == asset and
                    _time(item) and _time(receipt) and _time(item) < _time(receipt) and
                    item.get('id') not in reviewed and _confirmed(item)):
                candidates.append({'event_id': item.get('id'), 'txid': item.get('txid'),
                                   'time': item.get('time'), 'asset': asset,
                                   'interpretation': 'candidate_prior_inflow_not_fungible_continuity'})
                if item.get('id'):
                    reviewed.append(item['id'])
        if receipt.get('edge_semantics') in ('utxo_output', 'utxo_input') or report.get('network') == 'bitcoin-mainnet':
            stopping.append('BTC input and output values were not allocated across transactions.')

    # Register chain observations only when their source has a verifiable digest.
    sources = {s.get('id'): s for s in report.get('sources', []) if isinstance(s, dict)}
    evidence_by_id = {e.get('id'): e for e in report.get('evidence', []) if isinstance(e, dict)}
    evidence_ids, source_ids = [], []
    report.setdefault('evidence', [])
    existing_ids = {e.get('id') for e in report['evidence'] if isinstance(e, dict)}
    derived_by_origin = {}
    event_index = {t.get('id'): t for t in transactions}
    for event_id in dict.fromkeys(x for x in reviewed if isinstance(x, str)):
        event = event_index.get(event_id)
        if not event:
            continue
        for eid in event.get('evidence_ids', []):
            evidence = evidence_by_id.get(eid)
            source = sources.get(evidence.get('source_id')) if evidence else None
            digest = source.get('sha256') if source else None
            if not evidence or not source or not digest or evidence.get('artifact_sha256') != digest:
                continue
            if eid in derived_by_origin:
                derived_id = derived_by_origin[eid]
                if derived_id not in evidence_ids:
                    evidence_ids.append(derived_id)
                    source_ids.append(source['id'])
                continue
            derived_id = 'FUND-CHAIN-' + re.sub(r'[^A-Za-z0-9_-]', '-', str(eid))
            suffix = 1
            base_id = derived_id
            while derived_id in existing_ids:
                suffix += 1
                derived_id = base_id + '-' + str(suffix)
            derived = {'id': derived_id, 'source_id': source['id'], 'kind': 'fund_provenance',
                       'origin': evidence.get('origin', source.get('origin')),
                       'scope': 'Receipt-specific chain research reference; economic source remains unknown.',
                       'observed_at': evidence.get('observed_at', source.get('retrieved_at')),
                       'locator': evidence.get('locator'), 'artifact_sha256': digest,
                       'observation': 'Derived reference to reviewed chain evidence for this receipt-specific procedure.',
                       'supporting_evidence_ids': [eid],
                       'semantic': {'subjects': [{'object': report.get('subject'), 'network': report.get('network')}],
                                    'verification': 'observed_chain_provenance',
                                    'limitations': ['Chain observation only; it does not verify economic provenance, ownership, or fund continuity.']}}
            report['evidence'].append(derived)
            existing_ids.add(derived_id)
            derived_by_origin[eid] = derived_id
            evidence_ids.append(derived_id)
            source_ids.append(source['id'])
    evidence_ids = list(dict.fromkeys(evidence_ids)); source_ids = list(dict.fromkeys(source_ids))
    result = {'status': 'completed' if receipt and evidence_ids else 'incomplete',
              'economic_status': 'unknown', 'receipt_event_id': receipt.get('id') if receipt else None,
              'receipt_candidates': [t.get('id') for t in outputs], 'reviewed_items': list(dict.fromkeys(reviewed)),
              'unresolved_branches': unresolved, 'candidate_prior_inflows': candidates,
              'stopping_conditions': stopping,
              'required_documents': ['Customer acquisition or earning records matched to this receipt.',
                                     'Exchange withdrawal or custody records that identify the specific transaction.'],
              'evidence_ids': evidence_ids, 'source_ids': source_ids,
              'limitations': ['Observed chain ancestry is not verified economic provenance.',
                              'Prior account inflows are candidates only; account history does not establish fungible continuity.',
                              'Service, CEX, contract, bridge, and shared-protocol boundaries require separate records.']}
    report['receipt_source_research'] = result
    report.setdefault('limitations', []).extend(value for value in result['limitations'] if value not in report.get('limitations', []))
    report['limitations'].extend(value for value in stopping if value not in report['limitations'])
    if not receipt:
        report.setdefault('source_of_funds', {})['explanation'] = 'A unique confirmed receipt was not selected. Economic source remains unknown; select the exact output or event for further research.'
    if receipt and evidence_ids and 'checks' in report:
        from investigation_record import record_check
        record_check(report, 'source_of_funds', 'COMPLETED', sources=source_ids,
                     evidence=evidence_ids, results=['UNKNOWN'], limitations=result['limitations'])
        check = report['checks']['source_of_funds']
        check.update(procedure={'method': 'Review the exact receipt and available explicit BTC outpoints.',
                     'reviewed_items': result['reviewed_items']}, coverage={'receipt_event_id': receipt.get('id'),
                     'economic_provenance_verified': False})
        report.setdefault('source_of_funds', {}).update(status='unsubstantiated', evidence_ids=evidence_ids,
            explanation='The bounded chain review did not establish economic origin.', limitations=result['limitations'],
            required_documents=result['required_documents'])
    return result
