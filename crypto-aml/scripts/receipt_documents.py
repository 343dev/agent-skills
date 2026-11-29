"""Compare local document extracts with an exact receipt without authenticating the documents."""
import hashlib
import re
from decimal import Decimal
from pathlib import Path

from collect import utc_now
from identity import canonical_address, network_identity
from source_of_funds import _time

LIMIT = 16 * 1024 * 1024
SUFFIXES = {'.pdf', '.csv', '.txt'}
FIELDS = ('network', 'txid', 'recipient', 'asset', 'amount', 'time')


def compare(receipt, row, recipient):
    """Compare exact identifiers, asset, amount, and timestamps with declared offsets."""
    def address(network, value):
        return canonical_address(network, value) if value else None

    def timestamp(value):
        return _time({'time': value})

    comparisons = {}
    for name in FIELDS:
        value = row.get(name)
        if not isinstance(value, str) or not value.strip():
            comparisons[name] = 'missing'
            continue
        try:
            if name == 'network':
                same = network_identity(value) == network_identity(receipt['chain'])
            elif name == 'txid':
                same = value.lower() == receipt['txid'].lower()
            elif name == 'recipient':
                same = address(receipt['chain'], value) == address(receipt['chain'], recipient)
            elif name == 'asset':
                same = value == receipt['asset']
            elif name == 'amount':
                decimals = receipt['decimals']
                if decimals is None:
                    comparisons[name] = 'missing_chain_value'
                    continue
                valid = re.fullmatch(r'[0-9]{1,160}(?:\.[0-9]{1,36})?', value)
                expected = Decimal((0, tuple(map(int, receipt['amount_raw'])), -decimals))
                same = bool(valid and Decimal(value) == expected)
            else:
                observed, stated = timestamp(receipt['time']), timestamp(value)
                if stated is None:
                    comparisons[name] = 'invalid'
                    continue
                same = observed == stated
            comparisons[name] = 'consistent' if same else 'different'
        except (TypeError, ValueError):
            comparisons[name] = 'invalid'
    # A different time can refer to an exchange processing event, not execution.
    identity = ('network', 'txid', 'recipient', 'asset', 'amount')
    if comparisons['txid'] != 'consistent':
        status = 'not_linked'
    elif any(comparisons[k] == 'different' for k in identity):
        status = 'contradictory'
    elif all(comparisons[k] == 'consistent' for k in identity):
        status = 'consistent_fields'
    else:
        status = 'incomplete'
    return status, comparisons


def review_extracts(report, rows, extracts_dir):
    """Retain private redacted extracts and compare selected receipt fields."""
    research = report.get('receipt_source_research', {})
    receipt = next((t for t in report['transactions'] if t['id'] == research.get('receipt_event_id')
                    and t.get('confirmed') is True), None)
    if receipt is None:
        raise ValueError('Select one confirmed receipt before document review.')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 20:
        raise ValueError('Supply 1 to 20 document extracts.')
    node = next((n for n in report['nodes'] if n['id'] == receipt['to']), {})
    if report.get('document_comparisons'):
        raise ValueError('This investigation already contains document comparisons.')
    out = Path(extracts_dir)
    out.mkdir(mode=0o700, exist_ok=False)
    for i, row in enumerate(rows, 1):
        source_file = Path(row['file'])
        if source_file.is_symlink() or not source_file.is_file() or source_file.suffix.lower() not in SUFFIXES:
            raise ValueError('Select a regular local CSV, PDF or TXT extract.')
        with source_file.open('rb') as stream:
            body = stream.read(LIMIT + 1)
        if not body or len(body) > LIMIT:
            raise ValueError('A document extract must be nonempty and at most 16 MiB.')
        digest = hashlib.sha256(body).hexdigest()
        private_path = out / ('extract-' + str(i) + source_file.suffix.lower())
        from evidence_package import _check_raw_secrets
        private_path.write_bytes(body)
        private_path.chmod(0o600)
        try:
            _check_raw_secrets(private_path)
        except ValueError:
            private_path.unlink()
            raise
        stamp = utc_now()
        source_id = 'DOC-EXTRACT-' + str(i)
        limits = ['The user supplied this extract. The document and account holder are not authenticated.',
                  'Matching fields do not establish the economic source or ownership of the funds.']
        report['sources'].append({'id': source_id, 'url': 'user-document:' + source_id, 'status': 'ok',
                                  'retrieved_at': stamp, 'origin': 'USER_DOCUMENT', 'scope': limits[0],
                                  'sha256': digest, 'bytes': len(body)})
        evidence_id = source_id + '-E'
        report['evidence'].append({'id': evidence_id, 'source_id': source_id, 'kind': 'document',
                                   'origin': 'USER_DOCUMENT', 'scope': limits[0], 'observed_at': stamp,
                                   'locator': private_path.resolve().as_uri(), 'artifact_sha256': digest,
                                   'observation': 'User document extract for comparison with the selected receipt.',
                                   'semantic': {'subjects': [{'object': report['subject'], 'network': report['network']}],
                                                'verification': 'unverified_user_document', 'limitations': limits}})
        result, observations = compare(receipt, row, node.get('address'))
        message = {'consistent_fields': 'The extract agrees with the receipt identifier, network, asset, amount and recipient.',
                   'not_linked': 'The extract does not identify the receipt TXID.',
                   'contradictory': 'The extract has fields that disagree with the identified receipt.',
                   'incomplete': 'The extract has insufficient data for comparison with the receipt.'}[result]
        if observations['time'] == 'different':
            message += ' The document time differs from the on-chain time.'
        report.setdefault('document_comparisons', []).append({'evidence_ids': [evidence_id], 'receipt_event_id': receipt['id'],
                                                               'status': result, 'fields': observations})
        report.setdefault('sof_documents', []).append(f'{message} Reference: {evidence_id}. {limits[0]}')
    return report
