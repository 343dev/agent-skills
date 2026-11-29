"""Network-scoped account identity. Recipient tags are not account identities."""
import json
import re
from copy import deepcopy
from urllib.parse import quote

EVM = {'ethereum': 1, 'polygon': 137, 'arbitrum': 42161, 'optimism': 10, 'base': 8453,
       'avalanche': 43114, 'bsc': 56}
ALIASES = {'BTC': 'bitcoin', 'LTC': 'litecoin', 'BCH': 'bitcoin-cash', 'DOGE': 'dogecoin',
           'ETH': 'ethereum', 'AVAX': 'avalanche', 'BSC': 'bsc', 'TRON': 'tron',
           'TRX': 'tron', 'XRP': 'xrpl', 'THOR': 'thorchain'}
ADDRESS_KINDS = {'address', 'cex', 'service', 'contract', 'bridge', 'protocol_boundary'}


def network_identity(chain, chain_id=None):
    if not isinstance(chain, str) or not chain:
        raise ValueError('An explicit blockchain network is required.')
    if chain.startswith('eip155:'):
        number = int(chain.split(':', 1)[1])
        if chain_id is not None and int(chain_id) != number:
            raise ValueError('Conflicting EVM chain IDs.')
        return 'eip155:' + str(number)
    chain = ALIASES.get(chain, chain).lower()
    base = chain.removesuffix('-mainnet')
    if base in EVM:
        if chain_id is not None and int(chain_id) != EVM[base]:
            raise ValueError('Conflicting EVM network and chain ID.')
        return 'eip155:' + str(EVM[base])
    if chain_id is not None:
        raise ValueError('chain_id requires an explicit EVM network.')
    return base + '-mainnet' if '-' not in chain or chain.endswith('-mainnet') else chain


def normalized_address(chain, address, chain_id=None):
    network = network_identity(chain, chain_id)
    if not isinstance(address, str) or not address or address != address.strip():
        raise ValueError('A nonempty address without outer whitespace is required.')
    if network.startswith('eip155:'):
        if not re.fullmatch(r'0x[0-9a-fA-F]{40}', address):
            raise ValueError('Invalid EVM address.')
        return address.lower()
    if network == 'tron-mainnet':
        from normalize import tron_address
        return tron_address(address)
    # Bech32 is case insensitive, but mixed case is invalid. Base58 stays case sensitive.
    if network in ('bitcoin-mainnet', 'litecoin-mainnet') and address.lower().startswith(('bc1', 'ltc1')):
        if address != address.lower() and address != address.upper():
            raise ValueError('Mixed-case Bech32 address.')
        return address.lower()
    return address


def canonical_address(chain, address, chain_id=None):
    return 'address:' + network_identity(chain, chain_id) + ':' + quote(normalized_address(chain, address, chain_id), safe='')


def recipient_identity(chain, address, *, destination_tag=None, memo=None, chain_id=None):
    """Keep a custodial recipient separate from the account that receives a payment."""
    account = canonical_address(chain, address, chain_id)
    if destination_tag is None and memo is None:
        return account
    detail = json.dumps({'destination_tag': str(destination_tag) if destination_tag is not None else None,
                         'memo': memo}, sort_keys=True, separators=(',', ':'))
    return account + ':recipient:' + quote(detail, safe='')


def merge_node(current, incoming):
    """Keep every source assertion. Do not choose a winner for conflicting labels."""
    for field, value in incoming.items():
        if field not in current:
            current[field] = deepcopy(value)
        elif current[field] != value:
            if isinstance(value, list) and isinstance(current[field], list):
                for entry in value:
                    if entry not in current[field]:
                        current[field].append(deepcopy(entry))
            elif field not in ('id', 'address', 'chain', 'label'):
                conflict = {'field': field, 'values': [deepcopy(current[field]), deepcopy(value)]}
                if conflict not in current.setdefault('identity_conflicts', []):
                    current['identity_conflicts'].append(conflict)
    assertions = current.setdefault('attribution_observations', [])
    if any(k in incoming for k in ('source_id', 'label', 'risk', 'attribution')):
        assertion = {k: deepcopy(incoming[k]) for k in ('label', 'kind', 'risk', 'source_id', 'evidence_ids', 'attribution', 'retrieved_at') if k in incoming}
        if assertion and assertion not in assertions:
            assertions.append(assertion)
    return current


def canonicalize_report(report):
    """Merge account nodes and rewrite references in place. Unknown networks stay explicit."""
    default = report.get('network', report.get('chain'))
    hints = {}
    for tx in report.get('transactions', []):
        for side in ('from', 'to'):
            if tx.get('chain'):
                hints.setdefault(tx.get(side), set()).add(tx['chain'])
    mapping, nodes = {}, {}
    for original in report.get('nodes', []):
        node = deepcopy(original)
        old = node['id']
        if node.get('kind') in ADDRESS_KINDS:
            chains = hints.get(old, set())
            chain = node.get('chain') or (next(iter(chains)) if len(chains) == 1 else default)
            if chain:
                address = node.get('address') or (old if not old.startswith('address:') else None)
                if address:
                    try:
                        identifier = canonical_address(chain, address, node.get('chain_id'))
                    except ValueError:
                        if node.get('address'):
                            raise
                        # Legacy display aliases are not validated account identifiers.
                        identifier = None
                    if identifier:
                        node.update(id=identifier,
                                    address=normalized_address(chain, address, node.get('chain_id')),
                                    chain=network_identity(chain, node.get('chain_id')))
        mapping[old] = node['id']
        if node['id'] not in nodes:
            nodes[node['id']] = node
        else:
            current = nodes[node['id']]
            if 'attribution_observations' not in current:
                assertion = {k: deepcopy(current[k]) for k in ('label', 'kind', 'risk', 'source_id', 'evidence_ids', 'attribution', 'retrieved_at') if k in current}
                current['attribution_observations'] = [assertion] if assertion else []
            merge_node(current, node)
    report['nodes'] = list(nodes.values())
    # Only rewrite semantic graph fields. Never alter raw evidence or display text.
    for name in ('transactions', 'flows', 'cross_chain_links'):
        for item in report.get(name, []):
            for field in ('from', 'to'):
                item[field] = mapping.get(item.get(field), item.get(field))
    for item in report.get('findings', []):
        if 'node_ids' in item:
            item['node_ids'] = list(dict.fromkeys(mapping.get(x, x) for x in item['node_ids']))
    subject = report.get('subject_node_id', report.get('subject'))
    if isinstance(subject, str) and subject in mapping:
        report['subject_node_id'] = mapping[subject]
    return report
