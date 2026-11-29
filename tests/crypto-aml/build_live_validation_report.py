"""Build an evidence-linked report from retained live samples. No network requests."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))

from analyze import analyze
from identity import canonicalize_report
from normalize import Normalizer, hexint, iso
from protocol_evidence import action_links
from render_report import render
from review import validate
from thorchain import _action

LIVE = Path(__file__).with_name('fixtures') / 'midgard'


def build(*, latest=False):
    report = json.loads((ROOT/'assets/report-template.json').read_text())
    manifest = json.loads((LIVE/'native-continuation/manifest.json').read_text())
    report.update(case_id='LIVE-ETH-BTC-VALIDATION', reported_at=manifest['collection_completed_utc'],
        content_language='en', language='en', network='ethereum-mainnet',
        scope='Retained live ETH inbound, THORChain streaming-marked action, BTC outbound, and one recipient-history snapshot.',
        summary='The ETH transaction executed successfully. THORChain maps it to a BTC output visible in the mempool. BTC confirmation and economic source remain unresolved.',
        stop_reason='The exact BTC output was unspent at retrieval. No later spending transaction was found. Confirmation, sanctions, ownership, and economic source require further checks.')
    report['nodes'] = []
    payloads = {}

    def retain(record, path, identifier):
        body = path.read_bytes()
        if hashlib.sha256(body).hexdigest() != record['sha256']:
            raise ValueError('Live artifact digest mismatch: ' + str(path))
        source = {'id': identifier, 'url': record['url'], 'retrieved_at': record.get('response_received_utc', record.get('timestamp_utc', record.get('checked_at', record.get('started_at')))),
                  'status': 'ok', 'sha256': record['sha256'], 'bytes': len(body),
                  'coverage': 'One retained response. Source availability and full historical coverage are not assumed.'}
        evidence = {'id': identifier+'-E', 'source_id': identifier, 'kind': 'onchain',
                    'observed_at': source['retrieved_at'], 'artifact_sha256': source['sha256'],
                    'locator': path.resolve().as_uri(), 'observation': 'Retained public API response verified against its recorded SHA-256 digest.'}
        report['sources'].append(source); report['evidence'].append(evidence)
        return json.loads(body), source, evidence

    for index, record in enumerate(manifest['requests'], 1):
        path = LIVE/'native-continuation'/Path(record['artifact']).name
        payloads[path.name] = retain(record, path, 'NATIVE-'+str(index))
    swap_manifest = json.loads((LIVE/'swap-recheck/manifest.json').read_text())
    # The manifest is a list of request records with retained artifact names.
    records = swap_manifest.get('requests', swap_manifest.get('checks', [])) if isinstance(swap_manifest, dict) else swap_manifest
    protocol = {}
    for name in ('actions-by-inbound-txid.json', 'thornode-inbound-status.json'):
        record = next(r for r in records if Path(r.get('artifact', r.get('file', ''))).name == name)
        protocol[name] = retain(record, LIVE/'swap-recheck'/name, 'PROTOCOL-'+str(len(protocol)+1))

    tx, txsource, _ = payloads['ethereum-transaction.json']
    receipt, receiptsource, _ = payloads['ethereum-receipt.json']
    block, blocksource, _ = payloads['ethereum-block.json']
    tx, receipt, block = tx['result'], receipt['result'], block['result']
    if hexint(tx.get('chainId')) != 1:
        raise ValueError('Expected an Ethereum mainnet transaction.')
    if tx['blockHash'].lower() != block['hash'].lower() or tx['hash'].lower() not in [h.lower() for h in block['transactions']]:
        raise ValueError('ETH transaction and retained block disagree.')
    if receipt.get('blockNumber') != tx.get('blockNumber') or block.get('number') != tx.get('blockNumber'):
        raise ValueError('ETH transaction, receipt, and block heights disagree.')
    if tx.get('blockHash') != receipt.get('blockHash'):
        raise ValueError('ETH transaction and receipt blocks disagree.')
    if receipt.get('transactionHash', '').lower() != tx['hash'].lower() or hexint(receipt.get('status')) != 1:
        raise ValueError('ETH receipt must confirm successful execution of the exact transaction.')
    normalizer = Normalizer('ethereum-mainnet')
    normalizer.evm(tx, receipt, iso(hexint(block['timestamp'])), receiptsource,
                   (LIVE/'native-continuation/ethereum-receipt.json').resolve().as_uri(), {})
    for event in normalizer.evidence:
        event['id'] = 'ETH-'+event['id']
        event['supporting_source_ids'] = [txsource['id'], blocksource['id']]
    for rows in (normalizer.transactions.values(), normalizer.flows):
        for item in rows:
            item['evidence_ids'] = ['ETH-'+e for e in item['evidence_ids']]
            item['supporting_source_ids'] = [txsource['id'], blocksource['id']]
    report['nodes'].extend(normalizer.nodes.values())
    report['transactions'] = list(normalizer.transactions.values())
    report['flows'] = normalizer.flows
    report['evidence'].extend(normalizer.evidence)
    report['limitations'].extend(normalizer.notes)
    report['subject'] = tx['from']

    actions, _, action_evidence = protocol['actions-by-inbound-txid.json']
    row = actions['actions'][0]
    token = actions['meta']['nextPageToken']
    if token != actions['meta']['prevPageToken'] or len(actions['actions']) != 1:
        raise ValueError('A single protocol event is required for the validation report.')
    action = _action(row, action_evidence['id'], 'txid='+row['in'][0]['txID'], 0, 0, event_id=token)
    status, _, status_evidence = protocol['thornode-inbound-status.json']
    report['protocol_actions'] = [action, {'id': 'thor-status-'+row['in'][0]['txID'].lower(),
        'protocol': 'THORChain', 'operation': 'transaction_status', 'status': 'unknown', 'in': [], 'out': [],
        'evidence_ids': [status_evidence['id']], 'thornode_status': status}]
    canonicalize_report(report)
    action_links(report)
    btc, _, btc_evidence = payloads['bitcoin-outbound-transaction.json']
    target = next(e for e in row['out'] if e.get('txID') and e['coins'][0]['asset'] == 'BTC.BTC')
    if btc['txid'].lower() != target['txID'].lower():
        raise ValueError('BTC native and protocol transaction references disagree.')
    vout = next(i for i, output in enumerate(btc['vout']) if output.get('scriptpubkey_address') == target['address']
                and str(output['value']) == target['coins'][0]['amount'])
    spend, _, spend_evidence = payloads['bitcoin-outspend-vout-'+str(vout)+'.json']
    stats, _, stats_evidence = payloads['bitcoin-recipient-address-stats.json']
    history, _, history_evidence = payloads['bitcoin-recipient-confirmed-history.json']
    report['native_observations'] = [{'id': 'ETH-INBOUND', 'chain': 'ethereum-mainnet',
        'txid': tx['hash'], 'confirmed': True, 'finality': 'not_checked',
        'evidence_ids': [e['id'] for e in normalizer.evidence]}, {'id': 'BTC-OUTPUT', 'chain': 'bitcoin-mainnet', 'txid': btc['txid'],
        'vout': vout, 'address': target['address'], 'amount_raw': str(btc['vout'][vout]['value']),
        'confirmed': btc.get('status', {}).get('confirmed') is True, 'spent': spend.get('spent'),
        'evidence_ids': [btc_evidence['id'], spend_evidence['id'], stats_evidence['id'], history_evidence['id']]}]
    if btc.get('status', {}).get('confirmed') is not True:
        report['limitations'].append('BTC outbound is visible in the mempool, not confirmed in a block. Protocol completion is not native-chain finality.')
    report['limitations'] += ['The ETH receipt, transaction, and block come from one public RPC provider. Independent provider agreement and finalized-block checks were not performed.',
        'Recipient history is one bounded API snapshot. Its filename does not imply that every returned transaction is confirmed.',
        'The exact BTC output was unspent at retrieval. No onward spend or fund allocation is inferred.',
        'Sanctions, beneficial ownership, service attribution, and economic source were not assessed. Risk remains UNKNOWN.',
        'A completed streaming-marked action was observed. Its live pending-to-completed transition was not observed.']
    report['recommendations'] = ['Recheck BTC confirmation and the exact output spend status before tracing onward.',
        'Verify applicable sanctions, service attribution, and economic source with separate evidence.']
    def finding(identifier, statement, meaning, refs):
        report['findings'].append({'id': identifier, 'epistemic': 'fact', 'severity': 'info', 'category': 'unknown_sources',
                                   'statement': statement, 'meaning': meaning, 'evidence_ids': refs})
    finding('ETH-EXECUTED', 'The retained ETH receipt reports successful execution in the retained block.',
            'Execution does not establish beneficial ownership, finality, or economic source.',
            [e['id'] for e in normalizer.evidence])
    finding('PROTOCOL-MAPPING', 'Midgard and THORNode reference the same ETH inbound and BTC outbound.',
            'This is a protocol-mediated mapping, not a direct cross-chain on-chain transfer.', [action_evidence['id'], status_evidence['id']])
    finding('BTC-OBSERVED', 'The native BTC response contains the protocol destination and exact amount.',
            'The output is in the mempool and was unspent at retrieval. No subsequent transfer is established.',
            [btc_evidence['id'], spend_evidence['id'], history_evidence['id'], stats_evidence['id']])
    action_links(report)
    report['address_assessment']['assessed'] = True
    report['address_assessment']['gates']['adequate_scope'] = False
    report['collection_coverage'] = {'history_status': 'partial', 'native_btc_confirmed': False,
                                     'onward_spend_observed': False, 'recipient_snapshot_rows': len(history)}
    if latest:
        newest = json.loads((LIVE/'native-latest/manifest.json').read_text())
        updated = {}
        for index, record in enumerate(newest['requests'], 1):
            path = LIVE/'native-latest'/Path(record['artifact']).name
            updated[path.name] = retain(record, path, 'LATEST-'+str(index))
        outbound, outbound_source, outbound_evidence = updated['bitcoin-outbound-transaction.json']
        outspend, _, outspend_evidence = updated['bitcoin-outspend-vout-0.json']
        spending, spending_source, spending_evidence = updated['bitcoin-spending-transaction.json']
        if outbound['txid'].lower() != btc['txid'].lower() or outspend.get('spent') is not True:
            raise ValueError('Latest BTC outpoint status does not establish a spend.')
        if outspend.get('txid') != spending['txid'] or not any(
                vin.get('txid') == outbound['txid'] and vin.get('vout') == vout
                and vin.get('prevout', {}).get('scriptpubkey_address') == target['address']
                and vin.get('prevout', {}).get('value') == btc['vout'][vout]['value'] for vin in spending['vin']):
            raise ValueError('Spending transaction does not consume the exact protocol output.')
        native = Normalizer('bitcoin-mainnet')
        for raw, source, filename in [(outbound, outbound_source, 'bitcoin-outbound-transaction.json'),
                                      (spending, spending_source, 'bitcoin-spending-transaction.json')]:
            if raw.get('status', {}).get('confirmed') is not True:
                raise ValueError('Latest BTC transaction must be confirmed before integration.')
            native.btc(raw, source, (LIVE/'native-latest'/filename).resolve().as_uri())
        for event in native.evidence:
            event['id'] = 'BTC-'+event['id']
        for rows in (native.transactions.values(), native.flows):
            for item in rows:
                item['evidence_ids'] = ['BTC-'+e for e in item['evidence_ids']]
        # Keep native transaction nodes, merge only canonical account identities.
        by_id = {n['id']: n for n in report['nodes']}
        for node in native.nodes.values():
            if node['id'] not in by_id:
                node.setdefault('chain', 'bitcoin-mainnet')
                report['nodes'].append(node)
        report['transactions'].extend(native.transactions.values())
        report['flows'].extend(native.flows)
        report['evidence'].extend(native.evidence)
        report['limitations'].extend(native.notes)
        old_native = next(o for o in report['native_observations'] if o['id'] == 'BTC-OUTPUT')
        old_native['id'] = 'BTC-OUTPUT-EARLIER-SNAPSHOT'
        report['native_observations'].remove(old_native)
        report['native_observation_history'] = [old_native]
        report['native_observations'].append({**old_native, 'id': 'BTC-OUTPUT', 'confirmed': True, 'spent': True,
            'spending_txid': spending['txid'], 'evidence_ids': [outbound_evidence['id'], outspend_evidence['id'], spending_evidence['id']]})
        report['reported_at'] = newest['collection_completed_utc']
        report['summary'] = 'ETH execution, the THORChain mapping, BTC block inclusion, and an exact later outpoint spend are supported. Economic ownership and source remain UNKNOWN.'
        report['stop_reason'] = 'Tracing reached a confirmed transaction that spends the exact BTC output. Allocation across its outputs and economic source require review.'
        report['scope'] = 'Retained live ETH execution, THORChain protocol evidence, confirmed BTC outbound, and the exact spending transaction.'
        report['limitations'].append('The earlier BTC mempool and unspent observations describe 2026-10-29 only. New responses on 2026-10-31 confirm inclusion and an exact spend. Earlier evidence is retained.')
        report['limitations'].append('The exact outpoint spend is confirmed. Specific output allocation, change detection, and common ownership are not inferred.')
        report['limitations'] = [v for v in report['limitations'] if v not in (
            'BTC outbound is visible in the mempool, not confirmed in a block. Protocol completion is not native-chain finality.',
            'The exact BTC output was unspent at retrieval. No onward spend or fund allocation is inferred.')]
        prior = next(f for f in report['findings'] if f['id'] == 'BTC-OBSERVED')
        prior['statement'] = 'The earlier 2026-10-29 BTC response contained the protocol destination and exact amount.'
        prior['meaning'] = 'That snapshot reported mempool and unspent status. The later snapshot supersedes those states without deleting the earlier evidence.'
        finding('BTC-EXACT-SPEND', 'A confirmed transaction spends the exact BTC outbound outpoint.',
                'This proves outpoint continuity, not allocation to particular outputs or beneficial ownership.',
                [outbound_evidence['id'], outspend_evidence['id'], spending_evidence['id']])
        report['collection_coverage'].update(native_btc_confirmed=True, onward_spend_observed=True)
        canonicalize_report(report)
        action_links(report)
    report = analyze(report)
    errors = validate(report)
    if errors:
        raise ValueError('\n'.join(errors))
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--latest', action='store_true', help='Integrate the retained confirmed BTC spend snapshot.')
    args = parser.parse_args()
    report = build(latest=args.latest)
    args.out.mkdir(parents=True, exist_ok=False)
    (args.out/'report.json').write_text(json.dumps(report, indent=2)+'\n')
    (args.out/'report.html').write_text(render(report))
