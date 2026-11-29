"""Bounded counterparty ranking from normalized transfer observations."""
from collections import defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import time


def investigate(transactions, *, subject, depth=1, max_counterparties=20,
                max_requests=100, max_seconds=120, collector=None, is_cex=None,
                shared_vaults=(), receipt_txids=(), sof_txids=(),
                receipt_time=None, sof_time=None, attribution_hints=()):
    """Rank counterparties by asset-relative volume, activity, and recency.

    ``collector(address, remaining_depth)`` may return a collection mapping with
    normalized ``transactions``. Collection errors do not stop other branches.
    This function does not infer ownership, risk, or fund continuity.
    """
    if type(depth) is not int or not 0 <= depth <= 3:
        raise ValueError('depth must be between 0 and 3')
    if type(max_counterparties) is not int or not 1 <= max_counterparties <= 100:
        raise ValueError('max_counterparties must be between 1 and 100')
    if type(max_requests) is not int or not 0 <= max_requests <= 1000:
        raise ValueError('max_requests must be between 0 and 1000')
    if not isinstance(max_seconds, (int, float)) or not 0 < max_seconds <= 1800:
        raise ValueError('max_seconds must be greater than 0 and at most 1800')
    if not isinstance(subject, str) or not subject:
        raise ValueError('subject is required')
    cex = is_cex or (lambda address: False)
    vaults = set(shared_vaults)
    target_txids = {value.lower() for value in (*receipt_txids, *sof_txids)
                    if isinstance(value, str) and value}
    target_times = [value for value in (receipt_time, sof_time) if isinstance(value, str) and value]
    hints_by_address = defaultdict(list)
    for hint in attribution_hints:
        if not isinstance(hint, dict) or not isinstance(hint.get('address'), str):
            continue
        evidence = hint.get('evidence_ids')
        if isinstance(hint.get('hint'), str) and hint['hint'] and isinstance(evidence, (list, tuple)) and any(
                isinstance(item, str) and item for item in evidence):
            hints_by_address[hint['address']].append({
                'hint': hint['hint'], 'evidence_ids': list(dict.fromkeys(
                    item for item in evidence if isinstance(item, str) and item))})
    started = time.monotonic()
    state = {'calls': 0, 'reviewed': 0, 'failures': 0, 'discovered': set(), 'sampled': False, 'visited': {subject}}

    def rank(subject_address, rows, remaining_depth):
        aggregate = defaultdict(lambda: {'volumes': defaultdict(Decimal), 'count': 0,
                                         'latest': None, 'earliest': None, 'evidence': [], 'txids': set(), 'priority': 0})
        seen = set()
        for tx in rows:
            identity = tx.get('id')
            if not isinstance(identity, str) or not identity:
                identity = (tx.get('chain'), tx.get('txid'), tx.get('event_locator'), tx.get('from'),
                            tx.get('to'), tx.get('asset'), tx.get('amount_raw'))
            try:
                duplicate = identity in seen
                seen.add(identity)
            except TypeError:
                # Malformed, unhashable provider identifiers are not evidence.
                continue
            if duplicate:
                continue
            seen.add(identity)
            sender, recipient = tx.get('from'), tx.get('to')
            if subject_address == sender:
                address = recipient
            elif subject_address == recipient:
                address = sender
            else:
                continue
            if not isinstance(address, str) or not address or address == subject_address:
                continue
            asset = tx.get('asset')
            if not isinstance(asset, str) or not asset:
                continue
            try:
                amount, decimals = Decimal(str(tx['amount_raw'])), tx.get('decimals')
                if amount < 0 or not amount.is_finite() or type(decimals) is not int or not 0 <= decimals <= 36:
                    continue
                amount /= Decimal(10) ** decimals
            except (KeyError, InvalidOperation, ValueError, TypeError):
                continue
            bucket = aggregate[address]
            bucket['volumes'][asset] += amount
            bucket['count'] += 1
            stamp = tx.get('time')
            if isinstance(stamp, str):
                bucket['latest'] = max(filter(None, (bucket['latest'], stamp)), default=stamp)
                bucket['earliest'] = min(filter(None, (bucket['earliest'], stamp)), default=stamp)
            evidence_ids = tx.get('evidence_ids', [])
            if isinstance(evidence_ids, (list, tuple)):
                bucket['evidence'].extend(item for item in evidence_ids if isinstance(item, str) and item)
            txid = tx.get('txid')
            if isinstance(txid, str) and txid:
                bucket['txids'].add(txid.lower())
                if txid.lower() in target_txids:
                    bucket['priority'] += 2
            if target_times and isinstance(stamp, str):
                try:
                    parsed = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
                    targets = [datetime.fromisoformat(value.replace('Z', '+00:00')) for value in target_times]
                    if parsed.tzinfo is not None:
                        # Favor transactions at or before receipt/SoF time; recency is a lead only.
                        prior = [value for value in targets if value.tzinfo is not None and parsed <= value]
                        if prior:
                            bucket['priority'] += 1
                except ValueError:
                    pass

        # Each asset has its own volume ordering. Only ordinal ranks are combined;
        # raw quantities from unlike assets are never compared or added.
        by_asset = defaultdict(list)
        for address, bucket in aggregate.items():
            for asset, volume in bucket['volumes'].items():
                by_asset[asset].append((address, volume))
        ranks, percentiles = defaultdict(dict), defaultdict(list)
        for asset, values in by_asset.items():
            ordered = sorted(values, key=lambda item: (-item[1], item[0]))
            size = len(ordered)
            for position, (address, _) in enumerate(ordered, 1):
                ranks[address][asset] = position
                percentiles[address].append(1.0 if size == 1 else (size - position) / (size - 1))

        state['discovered'].update(aggregate)
        ranked = []
        for address, bucket in aggregate.items():
            is_vault = address in vaults
            is_exchange = bool(cex(address))
            stop_reason = ('shared_vault' if is_vault else 'cex' if is_exchange else None)
            ranked.append({
                'address': address,
                'volume_by_asset': {asset: str(value) for asset, value in sorted(bucket['volumes'].items())},
                'volume_rank_by_asset': dict(sorted(ranks[address].items())),
                'volume_percentile': sum(percentiles[address]) / len(percentiles[address]),
                'frequency': bucket['count'], 'first_seen': bucket['earliest'],
                'last_seen': bucket['latest'],
                'relevance': 'shared_vault' if is_vault else 'cex' if is_exchange else 'counterparty',
                'stopped': is_vault or is_exchange,
                'depth': depth - remaining_depth + 1,
                'provenance': list(dict.fromkeys(bucket['evidence'])),
                'attribution_hints': list(hints_by_address.get(address, [])),
                'upstream_priority': bucket['priority'], 'stop_reason': stop_reason})
        ranked.sort(key=lambda row: (-row['upstream_priority'], -row['volume_percentile'], -row['frequency'],
                                     row['last_seen'] or '', row['address']))
        if len(ranked) > max_counterparties:
            state['sampled'] = True
        ranked = ranked[:max_counterparties]

        if collector and remaining_depth > 0:
            for row in ranked:
                address = row['address']
                if row['stopped']:
                    row['stop_reason'] = row['stop_reason'] or 'boundary'
                    continue
                if address in state['visited']:
                    row['stop_reason'] = 'visited'
                    continue
                if state['calls'] >= max_requests:
                    row['stop_reason'] = 'request_limit'
                    continue
                if time.monotonic() - started >= max_seconds:
                    row['stop_reason'] = 'time_limit'
                    continue
                state['visited'].add(address)
                state['calls'] += 1
                try:
                    collected = collector(address, remaining_depth - 1)
                    if not isinstance(collected, dict):
                        raise ValueError('Collector callback must return a mapping.')
                    row['collection'] = collected
                    if collected.get('status', 'ok') == 'ok':
                        state['reviewed'] += 1
                        row['stop_reason'] = 'depth_limit' if remaining_depth <= 1 else 'no_child_transactions'
                    else:
                        state['failures'] += 1
                        row['stop_reason'] = 'collection_unavailable'
                    child_rows = collected.get('transactions', [])
                    if child_rows and remaining_depth > 1:
                        if receipt_time:
                            bounded = []
                            for child in child_rows:
                                stamp = child.get('time') if isinstance(child, dict) else None
                                try:
                                    child_time = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
                                    receipt = datetime.fromisoformat(receipt_time.replace('Z', '+00:00'))
                                    if child_time.tzinfo is not None and receipt.tzinfo is not None and child_time <= receipt:
                                        bounded.append(child)
                                except (AttributeError, ValueError):
                                    continue
                            child_rows = bounded
                        if child_rows:
                            row['stop_reason'] = None
                            row['investigation'] = rank(address, child_rows, remaining_depth - 1)
                        else:
                            row['stop_reason'] = 'receipt_time_context' if receipt_time else 'no_child_transactions'
                except Exception as error:
                    state['failures'] += 1
                    row['stop_reason'] = 'collection_unavailable'
                    row['collection'] = {'status': 'unavailable', 'error': type(error).__name__}
        for row in ranked:
            if row['stop_reason'] is not None or row['stopped']:
                continue
            if not collector:
                row['stop_reason'] = 'collection_unavailable'
            elif remaining_depth <= 1:
                row['stop_reason'] = 'depth_limit'
        return ranked

    ranked = rank(subject, transactions, depth)
    limited = bool(collector and depth and (state['calls'] >= max_requests or
                   time.monotonic() - started >= max_seconds))
    return {'subject': subject, 'depth': depth, 'counterparties': ranked,
            'collection_calls': state['calls'], 'reviewed_count': state['reviewed'],
            'failure_count': state['failures'], 'discovered_count': len(state['discovered']),
            'sampling_used': state['sampled'],
            'unexamined_count': sum(1 for row in ranked if row.get('stop_reason') is not None),
            'collection_status': 'partial' if limited or state['failures'] or state['sampled'] else 'bounded',
            'as_of': datetime.now(timezone.utc).isoformat(),
            'limitations': ['Volume ordering uses within-asset ordinal ranks; raw amounts from different assets are not compared.',
                            'Observed transfers do not prove ownership, beneficial control, or economic fund continuity.',
                            'CEX and shared-vault labels stop recursive collection; labels require caller-supplied evidence.']}


counterparties = investigate
