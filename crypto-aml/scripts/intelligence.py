"""Bounded attribution checks and evidence reconciliation. No universal risk score."""
from datetime import datetime, timezone
from pathlib import Path
from identity import canonical_address, network_identity
from collect import utc_now


CURRENCIES = {'BTC': 'bitcoin', 'XBT': 'bitcoin', 'ETH': 'ethereum', 'XRP': 'xrpl', 'TRX': 'tron',
              'LTC': 'litecoin', 'BCH': 'bitcoin-cash', 'DOGE': 'dogecoin'}


def ofac_attributions(report):
    """Retain official records separately from network applicability and exposure."""
    sources = {s['id']: s for s in report.get('sources', [])}
    source = sources.get('OFAC', {})
    for match in report.get('sanctions', {}).get('matches', []):
        ticker = match.get('currency_annotation', '').rsplit(' - ', 1)[-1].strip()
        chain = CURRENCIES.get(ticker)
        chain = match.get('checked_network') or chain
        if not chain or match.get('network_applicability') == 'invalid_format':
            continue
        address = match['address']
        try:
            identity = canonical_address(chain, address)
        except ValueError:
            continue
        known = next((n for n in report.get('nodes', []) if n['id'] == identity), None)
        subject = report.get('subject_node_id') == identity
        if not report.get('subject_node_id'):
            from collect import normalized_address
            subject = (normalized_address(str(report.get('subject', ''))) == normalized_address(address)
                       and network_identity(report.get('network', chain)) == network_identity(chain))
        network_text = str(report.get('network', chain)).lower()
        declared_network = next((name for name in ('ethereum', 'polygon', 'arbitrum', 'tron', 'bitcoin', 'xrpl')
                                 if name in network_text), chain)
        network = network_identity(declared_network)
        annotation_networks = {'ETH': 'eip155:1', 'TRX': 'tron-mainnet', 'XRP': 'xrpl-mainnet',
                              'BTC': 'bitcoin-mainnet', 'XBT': 'bitcoin-mainnet'}
        applicability = match.get('network_applicability') or (
            'exact_network_match' if annotation_networks.get(ticker) == network else
            'cross_network_identifier_match' if ticker == 'ETH' and network.startswith('eip155:') else
            'unknown_applicability')
        from collect import normalized_address
        same_subject_identifier = normalized_address(match.get('checked_address', address)) == normalized_address(str(report.get('subject', '')))
        row = {'address': address, 'chain': chain, 'canonical_identity': identity,
               'official_record': dict(match), 'network_applicability': applicability,
               'category': 'sanctions', 'label': match.get('entity_name') or match['entity_uid'],
               'entity': match.get('entity_name'), 'source_id': 'OFAC', 'provider': 'OFAC',
               'source_family': 'OFAC-SDN', 'source_reference': 'https://sanctionssearch.ofac.treas.gov/Details.aspx?id=' + match['entity_uid'],
               'retrieved_at': source['retrieved_at'], 'checked_at': source['retrieved_at'],
               'data_as_of': report['sanctions'].get('list_as_of'), 'evidence_ids': ['OFAC-SCREEN'],
               'verification': 'official_record', 'attribution_type': 'official_exact_match',
               'precision': 'exact_address_and_currency_annotation', 'confidence': 'HIGH',
               'exposure_type': 'cross_network_identifier_match' if same_subject_identifier and applicability != 'exact_network_match' else
                                'exact_address_match' if subject else 'counterparty_exact_match',
               'limitations': 'Exact match in OFAC SDN digital-currency records. Currency annotations do not resolve every EVM deployment or legal applicability. A counterparty listing does not list the subject.'}
        if row not in report.setdefault('attribution_findings', []):
            report['attribution_findings'].append(row)
        if known:
            offset = report['attribution_findings'].index(row)
            if offset not in known.setdefault('attribution_ids', []):
                known['attribution_ids'].append(offset)


def reconcile(report, *, now=None, stale_days=30):
    """Keep all assertions. Unknown upstream origin never counts as independent proof."""
    now = now or datetime.now(timezone.utc)
    groups = {}
    sources = {s['id']: s for s in report.get('sources', [])}
    for row in report.get('attribution_findings', []):
        identity = canonical_address(row['chain'], row['address'])
        row['canonical_identity'] = identity
        row.setdefault('provider', row['source_id'])
        row.setdefault('source_reference', sources.get(row['source_id'], {}).get('url'))
        row.setdefault('attribution_type', {'provider_claim': 'provider_attribution', 'user_report': 'user_allegation',
                                          'official_record': 'official_exact_match'}.get(row.get('verification'), 'reviewed_attribution'))
        row.setdefault('source_family', 'unknown')
        stamp = row.get('data_as_of')
        try:
            date = datetime.fromisoformat(stamp.replace('Z', '+00:00'))
            age = (now - date).total_seconds() / 86400
            row['freshness'] = 'future_date_unverified' if age < -1 else 'stale' if age > stale_days else 'dated'
        except (AttributeError, ValueError, TypeError):
            row['freshness'] = 'provider_update_time_unknown'
        groups.setdefault(identity, []).append(row)
    reconciled = []
    for identity, rows in sorted(groups.items()):
        # Conflict requires incompatible assertions about the same claim, not different categories.
        conflicts = []
        for i, left in enumerate(rows):
            for right in rows[i + 1:]:
                same_claim = left.get('claim_key', left['category']) == right.get('claim_key', right['category'])
                polarity = left.get('assertion', 'present') != right.get('assertion', 'present')
                entity = left.get('entity') and right.get('entity') and left['entity'] != right['entity']
                if same_claim and (polarity or entity):
                    conflicts.append({'sources': [left['source_id'], right['source_id']],
                                      'retrieved_at': [left['retrieved_at'], right['retrieved_at']],
                                      'reason': 'Incompatible assertions remain unresolved. Publication lag, scope, and shared-service attribution require review.'})
        families = sorted({r['source_family'] for r in rows if r['source_family'] != 'unknown'})
        # Independence alone does not establish truth, especially for user reports or copied labels.
        corroboration = []
        for category in sorted({r['category'] for r in rows}):
            eligible = [r for r in rows if r['category'] == category and r.get('assertion', 'present') == 'present'
                        and r.get('verification') in ('official_record', 'independently_verified')
                        and r['freshness'] == 'dated']
            roots = {r['source_family'] for r in eligible if r['source_family'] != 'unknown'}
            if len(roots) > 1 and not conflicts:
                corroboration.append(category)
        reconciled.append({'canonical_identity': identity, 'source_ids': sorted({r['source_id'] for r in rows}),
                           'known_source_families': families, 'independence': 'not_established' if any(r['source_family'] == 'unknown' for r in rows) else 'declared_lineage_only',
                           'corroborated_categories': corroboration, 'conflicts': conflicts,
                           'status': 'unresolved_conflict' if conflicts else 'assertions_retained',
                           'evidence_ids': sorted({e for r in rows for e in r['evidence_ids']})})
    report['attribution_reconciliation'] = reconciled
    return reconciled


def attribution_targets(report, limit=4):
    """Select the subject and evidence-linked material counterparties, not arbitrary nodes."""
    nodes = {n['id']: n for n in report.get('nodes', [])}
    selected = []
    subject = report.get('subject_node_id')
    if subject in nodes:
        selected.append(nodes[subject])
    def visit(rows):
        for row in rows:
            node = nodes.get(row.get('address'))
            if node and row.get('provenance'):
                selected.append(node)
            visit(row.get('investigation', []))
    visit(report.get('counterparty_investigation', {}).get('counterparties', []))
    # Always include selected transaction participants, even when counterparty
    # packets exist. A discovered neighbour must not displace the receipt itself.
    for tx in report.get('transactions', []):
        if tx.get('txid', '').lower() == str(report.get('subject', '')).lower():
            selected.extend(nodes[tx[side]] for side in ('from', 'to') if tx.get(side) in nodes)
    # UTXO transaction nodes are not owners. Their observed address endpoints
    # can still be screened without assigning inputs to outputs.
    if not selected or len(selected) == 1:
        counts = {}
        for tx in report.get('transactions', []):
            if tx.get('counterparty_depth') is not None:
                continue
            for side in ('from', 'to'):
                identifier = tx.get(side)
                if identifier in nodes and nodes[identifier].get('address'):
                    counts[identifier] = counts.get(identifier, 0) + 1
        selected.extend(nodes[key] for key in sorted(counts, key=lambda key: (-counts[key], key)))
    result, seen = [], set()
    for node in selected:
        if not node.get('address') or not node.get('chain') or node['id'] in seen:
            continue
        if node.get('kind') == 'transaction':
            continue
        seen.add(node['id'])
        result.append(node)
    return result[:limit], [n['id'] for n in result[limit:]]


def screen_available(report, directory, *, mode='standard', fetcher=None, force=False, cache_ttl=300):
    """Screen unique canonical targets once during this investigation.

    Successful results are cached for this call only. Set ``force`` to bypass the
    cache. Failed requests are never cached, so a later target can retry.
    """
    from attribution import screen_goplus, CHAINS
    from collect import fetch
    directory = Path(directory)
    directory.mkdir(exist_ok=False)
    targets, omitted = attribution_targets(report, 9 if mode == 'deep' else 4)
    checks = []
    for i, node in enumerate(targets):
        chain = next((c for c in CHAINS if network_identity(c) == network_identity(node['chain'])), None)
        if not chain:
            checks.append({'identity': node['id'], 'provider': 'GoPlus', 'status': 'unsupported_network'})
            continue
        source_id = 'GOPLUS-AUTO-' + str(i)
        try:
            identity = canonical_address(chain, node['address'])
        except ValueError:
            checks.append({'identity': node['id'], 'provider': 'GoPlus', 'status': 'invalid_target'})
            continue
        source = screen_goplus(report, directory / str(i), node['address'], chain,
                               fetcher=fetcher or fetch, source_id=source_id,
                               force=force, cache_ttl=cache_ttl)
        checks.append({'identity': node['id'], 'provider': 'GoPlus', 'source_id': source['id'],
                       'status': source['status'],
                       'cached': source_id != source['id']})
    report['attribution_coverage'] = {'checks': checks, 'unqueried_material_identities': omitted,
                                    'limitations': ['OFAC SDN and GoPlus are different checks, not independent confirmation of each label. GoPlus upstream label origin and update times can be unknown. No hit is not clearance.']}
    ofac_attributions(report)
    reconcile(report)
    explain_findings(report)


def explain_findings(report):
    """Project attribution into the existing findings section, without upgrading the verdict."""
    known = {n['id'] for n in report.get('nodes', [])}
    for i, row in enumerate(report.get('attribution_findings', [])):
        identifier = 'ATTRIBUTION-' + str(i)
        if any(f.get('id') == identifier for f in report.get('findings', [])):
            continue
        official = row.get('verification') == 'official_record'
        conflict = next((g for g in report.get('attribution_reconciliation', []) if g['canonical_identity'] == row['canonical_identity']), {})
        subject = report.get('subject_node_id') == row['canonical_identity'] or (
            official and row.get('exposure_type') == 'exact_address_match')
        tx_subject = report.get('investigation', {}).get('object_type') == 'transaction'
        exact_events = [t for t in report.get('transactions', []) if t.get('confirmed') is True
                        and t.get('txid', '').lower() == str(report.get('subject', '')).lower()
                        and network_identity(t.get('chain')) == network_identity(report['network'])
                        and row['canonical_identity'] in (t.get('from'), t.get('to'))] if tx_subject else []
        explanation = ('The official list contains this address and currency annotation. Network applicability is recorded separately. This is not a legal conclusion.' if official else
                       'A provider or reporter attached this label. The label does not prove unlawful conduct.')
        uncertainty = row['limitations'] + (' Sources conflict. No version was selected.' if conflict.get('conflicts') else '')
        finding = {'id': identifier, 'category': row['category'], 'epistemic': 'fact' if official else 'probable',
                   'severity': 'HIGH' if official else 'info', 'statement': row['provider'] + ': ' + row['label'],
                   'meaning': explanation, 'object': row['canonical_identity'],
                   'claim': {'type': 'address_attribution', 'object': row['address'], 'network': row['chain']},
                   'evidence_ids': row['evidence_ids'], 'source_ids': [row['source_id']],
                   'checked_at': row['retrieved_at'], 'confidence': row['confidence'],
                   'exposure_type': row.get('exposure_type', 'provider_attributed_association'),
                   'limitations': [uncertainty], 'node_ids': [row['canonical_identity']] if row['canonical_identity'] in known else [],
                   'funds_link': 'This label concerns the named address only. It does not establish the origin of all funds or other users of a shared service.',
                   'reliability': 'Source: ' + row['provider'] + '. Retrieved: ' + row['retrieved_at'] + '. Data freshness: ' + row['freshness'] + '.',
                   'unknowns': uncertainty,
                   'transaction_ids': sorted({t['id'] for t in report.get('transactions', []) if row['canonical_identity'] in (t.get('from'), t.get('to'))}),
                   'assessment': 'address_assessment' if subject and not tx_subject else 'transaction_assessment' if exact_events else None,
                   'exposure_relation': 'identifier' if subject else 'direct' if exact_events else 'unconfirmed',
                   'fund_continuity': 'unknown',
                   'network_applicability': row.get('network_applicability')}
        existing = next((f for f in report.get('findings', [])
                         if f.get('statement') == 'GoPlus provider flag: ' + row['label']
                         and f.get('evidence_ids') == row['evidence_ids']), None)
        if existing is not None:
            finding['id'] = existing['id']
            existing.update(finding)
        else:
            report.setdefault('findings', []).append(finding)
    conflicts = sum(bool(g['conflicts']) for g in report.get('attribution_reconciliation', []))
    if conflicts:
        report.setdefault('limitations', []).append('Conflicting attribution remains unresolved for ' + str(conflicts) + ' address identities. All source versions are retained.')
    report.setdefault('limitations', []).extend(report.get('attribution_coverage', {}).get('limitations', []))
