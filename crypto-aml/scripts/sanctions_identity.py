"""Interpret official identifier records separately from legal applicability."""
from collect import OFAC_URL, normalized_address
from identity import network_identity

CURRENCY_NETWORKS = {'BTC': 'bitcoin-mainnet', 'XBT': 'bitcoin-mainnet', 'ETH': 'eip155:1',
                     'TRX': 'tron-mainnet', 'XRP': 'xrpl-mainnet'}


def currency_network(record):
    return CURRENCY_NETWORKS.get(record.get('currency_annotation', '').rsplit(' - ', 1)[-1].strip().upper())


def applicability(record, network):
    expected = currency_network(record)
    if not expected:
        return 'unknown_applicability'
    return 'exact_network_match' if expected == network_identity(network) else 'cross_network_identifier_match'


def exact_subject_records(report):
    """Return official records for the address subject in the declared network."""
    sanctions = report.get('sanctions', {})
    if (report.get('investigation', {}).get('object_type') != 'address' or
            sanctions.get('status') != 'identifier_match' or not sanctions.get('list_as_of')):
        return []
    source = next((s for s in report.get('sources', []) if s['id'] == 'OFAC'), {})
    if source.get('url') != OFAC_URL or source.get('status') != 'ok':
        return []
    return [(match, item['id']) for item in report.get('evidence', [])
            if item.get('kind') == 'screening' and item.get('source_id') == 'OFAC'
            and item['id'] in sanctions.get('evidence_ids', [])
            for match in sanctions.get('matches', [])
            if match in item.get('matches', []) and match.get('official_record')
            and normalized_address(match['address']) == normalized_address(report['subject'])
            and match.get('network_applicability') == applicability(match, report['network']) == 'exact_network_match']
