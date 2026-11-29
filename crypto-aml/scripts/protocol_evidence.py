"""Protocol endpoint links and independent source reconciliation. No vault taint."""
import hashlib
import re
from datetime import datetime, timezone


def txkey(value):
    return str(value or '').removeprefix('0x').lower()


def chain_of(endpoint):
    coins = endpoint.get('coins', [])
    return coins[0]['asset'].split('.', 1)[0].split('~', 1)[0] if coins else None


def _same_network(left, right):
    from identity import network_identity
    try:
        return network_identity(left) == network_identity(right)
    except (ValueError, TypeError):
        return False


def action_links(report):
    from identity import canonicalize_report, canonical_address, network_identity
    canonicalize_report(report)
    node_index = {n['id']: n for n in report.get('nodes', [])}
    links = []
    statuses = {}
    for record in report.get('protocol_actions', []):
        if record.get('operation') == 'transaction_status':
            statuses[txkey(record.get('inbound_txid', record['id'].removeprefix('thor-status-')))] = record
    for action in report.get('protocol_actions', []):
        if action.get('operation') == 'transaction_status':
            continue
        action.setdefault('limitations', ['Protocol linkage does not establish ownership or economic source. Native-chain confirmation requires separate native endpoint checks.'])
        action['confidence'] = 'MEDIUM'
        inputs = action.get('in', [])
        corroborations = [statuses[txkey(e.get('txID'))] for e in inputs if txkey(e.get('txID')) in statuses]
        actual = [e for status in corroborations for e in status['thornode_status'].get('out_txs', [])]
        planned = [e for status in corroborations for e in status['thornode_status'].get('planned_out_txs', [])]
        actual_ids = {txkey(e.get('id', e.get('txID'))) for e in actual
                      if txkey(e.get('id', e.get('txID'))) and txkey(e.get('id', e.get('txID'))) != '0' * 64}
        midgard_ids = {txkey(e.get('txID')) for e in action.get('out', []) if e.get('txID')}
        action['planned_outbounds'] = planned
        action['thornode_actual_outbounds'] = actual
        action['conflicts'] = ['Conflicting terminal execution states require review.'] if action.get('state_conflicts') else []
        if corroborations:
            action['evidence_ids'] = sorted(set(action['evidence_ids'] + [eid for status in corroborations for eid in status['evidence_ids']]))
            if midgard_ids and actual_ids and midgard_ids != actual_ids:
                action['conflicts'].append('Midgard and THORNode outbound transaction IDs differ. Indexing delay or conflicting state requires review.')
                action['confidence'] = 'LOW'
            elif midgard_ids and midgard_ids <= actual_ids:
                action['confidence'] = 'HIGH'
            elif midgard_ids and not actual_ids:
                action['conflicts'].append('Midgard reports outbound transactions but THORNode does not yet report actual outbounds.')
                action['confidence'] = 'LOW'
        else:
            action['limitations'].append('THORNode corroboration is unavailable or outside the request budget.')
        for side in ('in', 'out'):
            seen_endpoints = set()
            for index, endpoint in enumerate(action.get(side, [])):
                # Reconciliation can retain observed endpoint versions that differ
                # only in optional fields. Project one link per logical endpoint.
                endpoint_key = (endpoint.get('txID'), endpoint.get('address'), chain_of(endpoint))
                if endpoint_key in seen_endpoints:
                    continue
                seen_endpoints.add(endpoint_key)
                txid, address = endpoint.get('txID'), endpoint.get('address')
                if not address:
                    action['limitations'].append('An endpoint address is unknown.')
                    continue
                chain = chain_of(endpoint)
                try:
                    identifier = canonical_address(chain, address)
                except ValueError:
                    identifier = 'unresolved-address:' + str(chain) + ':' + address
                    action['limitations'].append('Endpoint network or address syntax is unresolved. This node cannot merge with a validated account.')
                if not identifier.startswith('unresolved-address:'):
                    account = {'id': identifier, 'address': address, 'label': address, 'kind': 'address',
                               'chain': network_identity(chain), 'evidence_ids': list(action['evidence_ids'])}
                    if identifier in node_index:
                        current = node_index[identifier]
                        current['evidence_ids'] = sorted(set(current.get('evidence_ids', []) + account['evidence_ids']))
                    else:
                        report.setdefault('nodes', []).append(account)
                        node_index[identifier] = account
                is_refund = action.get('operation') == 'refund' or (side == 'out' and any(address == e.get('address') and chain == chain_of(e) for e in inputs))
                native_observations = [o for o in report.get('native_observations', [])
                                       if txkey(o.get('txid')) == txkey(txid) and o.get('chain')
                                       and _same_network(o['chain'], chain)
                                       and o.get('protocol_action_id', action['id']) == action['id']
                                       and o.get('endpoint', side) == side and o.get('endpoint_index', index) == index] if chain else []
                native_confirmation = ('confirmed' if any(o.get('confirmed') is True and o.get('status') in (None, 'matched') for o in native_observations)
                                       else 'unconfirmed' if native_observations else 'not_checked')
                executed = bool(txid) and action.get('status') not in ('failed', 'error') and action.get('identity_quality') not in ('ambiguous_page_observation', 'ambiguous_candidate') and action.get('reconciliation_status') != 'ambiguous'
                status = 'observed' if executed else 'unreferenced_protocol_output' if endpoint.get('affiliate') else 'pending'
                kind = 'refund' if is_refund else 'cross_chain_link' if executed else 'unreferenced_protocol_output' if endpoint.get('affiliate') else 'pending_outbound'
                continuity = 'probable_link' if action['conflicts'] else 'confirmed_protocol_link' if executed else 'unconfirmed_link'
                link_id = 'thor-link-' + hashlib.sha256((action['id'] + side + str(chain) + str(txid) + address).encode()).hexdigest()[:24]
                links.append({'id': link_id, 'from': identifier if side == 'in' else action['id'],
                              'to': action['id'] if side == 'in' else identifier,
                              'protocol_action_id': action['id'], 'relation': 'observed' if executed and not action['conflicts'] else 'hypothesis',
                              'continuity': continuity, 'edge_semantics': kind, 'kind': kind,
                              'endpoint': side, 'address': address, 'chain': chain, 'txid': txid,
                              'coins': endpoint.get('coins', []), 'status': status,
                              'native_confirmation_status': native_confirmation,
                              'operation': action.get('operation'), 'time': action.get('time'),
                              'evidence_ids': list(action['evidence_ids']), 'confidence': action['confidence'],
                              'limitations': list(dict.fromkeys(action['limitations']))})
        action['execution'] = 'conflicting' if action['conflicts'] else 'failed' if action.get('status') in ('failed','error') else 'refund' if action.get('operation') == 'refund' else 'observed_outbound' if midgard_ids else 'pending_or_unknown'
    for action in report.get('protocol_actions', []):
        if isinstance(action.get('limitations'),list):
            action['limitations']=list(dict.fromkeys(action['limitations']))
    report['cross_chain_links'] = links
    return report


def display_projection(report, *, transaction_nodes=False):
    """Use separate action nodes. Never draw direct cross-chain on-chain transfers."""
    nodes, flows = [], []
    ids = set()
    actions = {a['id']: a for a in report.get('protocol_actions', []) if a.get('operation') != 'transaction_status'}
    for action in actions.values():
        nodes.append({'id': action['id'], 'label': action.get('protocol', '') + ' · ' + action.get('operation', ''),
                      'kind': 'protocol_action', 'action': action, 'evidence_ids': action['evidence_ids']})
    for link in report.get('cross_chain_links', []):
        action = actions.get(link.get('protocol_action_id'))
        if not action:
            continue
        endpoint_id = link['from'] if link.get('endpoint') == 'in' else link['to']
        if endpoint_id not in ids:
            nodes.append({'id': endpoint_id, 'label': link.get('address', endpoint_id), 'kind': 'address',
                          'address': link.get('address'), 'chain': link.get('chain'), 'evidence_ids': link['evidence_ids']})
            ids.add(endpoint_id)
        coins = link.get('coins', [])
        coin = coins[0] if coins else {}
        flows.append({**link, 'asset': coin.get('asset', 'unknown'), 'amount_raw': coin.get('amount_raw') or '0',
                      'decimals': 8, 'relation': 'protocol' if link.get('relation') == 'observed' else 'hypothesis',
                      'time': link.get('time') or report['reported_at'], 'cross_chain': True,
                      'fees': action.get('metadata', {}), 'conflicts': action.get('conflicts', []),
                      'streaming': action.get('metadata', {}).get('swap', {}).get('streamingSwapMeta', {}),
                      'source_chain': link.get('chain'), 'destination_chain': link.get('chain'),
                      'action': action, 'amount_unknown': not coin.get('amount_raw')})
    if not transaction_nodes:
        return nodes, flows
    # Split the display edge at its transaction reference. Protocol evidence is not
    # a native-chain confirmation. A native transaction node is reused when present.
    from identity import network_identity
    native_nodes = {n['id']: n for n in report.get('nodes', [])}
    expanded = []
    for flow in flows:
        if not flow.get('txid'):
            expanded.append(flow)
            continue
        try:
            network = network_identity(flow.get('chain'))
        except ValueError:
            expanded.append(flow)
            continue
        matches = [t for t in report.get('transactions', [])
                   if txkey(t.get('txid')) == txkey(flow['txid']) and t.get('confirmed') is True
                   and network_identity(t.get('chain')) == network]
        txnode = next((t[k] for t in matches for k in ('from', 'to')
                       if native_nodes.get(t[k], {}).get('kind') == 'transaction'), None)
        txnode = txnode or 'protocol-tx:' + network + ':' + txkey(flow['txid'])
        if txnode not in ids and txnode not in native_nodes:
            nodes.append({'id': txnode, 'label': flow['txid'], 'kind': 'transaction',
                          'chain': network, 'evidence_ids': flow['evidence_ids']})
            ids.add(txnode)
        inbound = flow.get('endpoint') == 'in'
        account = flow['from'] if inbound else flow['to']
        # Do not duplicate an existing native UTXO endpoint edge.
        native_edge = any(t.get('from') == (account if inbound else txnode)
                          and t.get('to') == (txnode if inbound else account) for t in matches)
        if not native_edge:
            expanded.append({**flow, 'id': flow['id'] + ':endpoint',
                             'from': account if inbound else txnode,
                             'to': txnode if inbound else account,
                             'native_confirmation': bool(matches), 'cross_chain': False,
                             'relation': 'onchain' if matches else 'hypothesis',
                             'edge_semantics': 'native_confirmation' if matches else 'protocol_endpoint_reference'})
        expanded.append({**flow, 'from': txnode if inbound else flow['from'],
                         'to': flow['to'] if inbound else txnode,
                         'edge_semantics': 'protocol_mediated'})
    return nodes, expanded
