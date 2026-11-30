#!/usr/bin/env python3
"""One read-only run: collect → normalize → screen → validate → offline HTML.

Automatic results never certify economic source or downgrade missing data to LOW.
"""
import argparse
import hashlib
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import collect
from prepare_report import prepare
from render_report import render
from review import validate


def screen(report, directory, xml=None, *, response=None):
    """One OFAC snapshot, exact public identifiers only; no graph propagation."""
    from collect import normalized_address, parse_sdn
    directory.mkdir(exist_ok=False)
    if response is not None:
        body, source = response
        source = dict(source)
    elif xml:
        source = {'url': xml.resolve().as_uri(), 'retrieved_at': collect.utc_now(), 'status':'ok', 'freshness':'unverified_local_snapshot'}
        try:
            with xml.open('rb') as snapshot:
                body = snapshot.read(collect.MAX_BYTES + 1)
            if len(body) > collect.MAX_BYTES:
                raise ValueError('OFAC snapshot exceeds 64 MiB.')
        except (OSError,ValueError) as error:
            body=None
            source.update(status='unavailable',error=str(error))
    else:
        body, source = collect.fetch(collect.OFAC_URL)
    if xml and report.get('investigation', {}).get('origin') in ('LIVE', 'RECORDED_HTTP'):
        sidecar = xml.with_suffix(xml.suffix + '.provenance.json')
        if not sidecar.is_file():
            raise ValueError('A saved OFAC response requires a .provenance.json sidecar with original acquisition metadata.')
        acquisition = json.loads(sidecar.read_text())
        if (acquisition.get('url') != collect.OFAC_URL or not acquisition.get('retrieved_at')
                or body is None or acquisition.get('sha256') != hashlib.sha256(body).hexdigest()):
            raise ValueError('Saved OFAC response provenance is invalid.')
        source.update(acquisition, origin='RECORDED_HTTP', recorded_from=acquisition['url'])
    source.update(id='OFAC', coverage='Exact digital-currency identifiers in SDN only; not all regimes, legal ownership rules or economic origin.')
    if body is not None:
        source.update(artifact='raw.xml', bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
        (directory/'raw.xml').write_bytes(body)
        try:
            published, rows = parse_sdn(body)
            # Parse the documented standard XML date, not the retrieval time.
            date = datetime.strptime(published, '%m/%d/%Y').replace(tzinfo=timezone.utc).isoformat()
            addresses = {n.get('address', n['id']) for n in report['nodes'] if n.get('kind') in ('address','cex','service','contract','bridge','protocol_boundary')}
            subject = str(report.get('subject', ''))
            is_tx = bool(__import__('re').fullmatch(r'(?:0x)?[0-9a-fA-F]{64}', subject))
            if subject and not is_tx:
                addresses.add(subject)
            by_address = {}
            for row in rows:
                by_address.setdefault(normalized_address(row['address']), []).append(row)
            matches = []
            # Contract emitters are relevant screening identifiers too, but their
            # presence does not establish all involved owners or legal interests.
            for tx in report['transactions']:
                if tx['asset'].startswith(('erc20:', 'trc20:')):
                    addresses.add(tx['asset'].split(':', 1)[1])
            from identity import canonical_address, network_identity
            network = report.get('network', '')
            declared_network = network
            try:
                network_id = network_identity(declared_network)
            except (ValueError, TypeError):
                network_id = None
            from sanctions_identity import applicability as network_applicability
            for address in sorted(addresses):
                for row in by_address.get(normalized_address(address), []):
                    try:
                        if network_id is None:
                            raise ValueError('Unknown network')
                        from collect import validate_sanctions_address
                        node = next((n for n in report['nodes'] if n.get('address') == address), {})
                        address_network = network_identity(node.get('chain', declared_network))
                        validate_sanctions_address(address_network, address)
                        applicability = network_applicability(row, address_network)
                    except (ValueError, TypeError):
                        applicability = 'invalid_format'
                    matches.append({**row, 'official_record': dict(row), 'checked_address':address,
                                    'network_applicability': applicability,
                                    **({'checked_network': address_network} if applicability != 'invalid_format' else {})})
            eid='OFAC-SCREEN'
            report['evidence'].append({'id':eid,'source_id':'OFAC','kind':'screening','observed_at':source['retrieved_at'],
                                      'locator':(directory/'raw.xml').resolve().as_uri(), 'artifact_sha256':source['sha256'],
                                      'observation':f'SDN snapshot {date}; exact comparison of {len(addresses)} public identifiers; matches: {len(matches)}. A local snapshot is not assumed to be current.' if xml else f'SDN snapshot {date}; {len(addresses)} identifiers checked, {len(matches)} matches.',
                                      'matches':matches})
            # Matches in counterparties must not be presented as listing the subject.
            subject_matches=[m for m in matches if normalized_address(m['address']) == normalized_address(report['subject'])]
            if is_tx:
                report['limitations'].append('OFAC compares addresses from observed events, not TXIDs. The sanctions conclusion for the entire transaction remains UNKNOWN until other participants/contracts are checked.')
            report['sanctions'].update(status='identifier_match' if subject_matches else 'UNKNOWN' if is_tx else 'counterparty_identifier_match' if matches else 'no_match_in_checked_dataset',
                                       regimes_checked=['OFAC SDN exact identifiers'],list_as_of=date,evidence_ids=[eid],
                                       checked_at=source['retrieved_at'], checked_objects=sorted(addresses),matches=matches,
                                       freshness='unverified_local_snapshot' if xml else
                                       'recorded_snapshot' if source.get('origin') == 'RECORDED_HTTP' else 'retrieved_live')
            if matches:
                report['findings'].append({'id':'OFAC-MATCH','epistemic':'fact','severity':'HIGH','category':'sanctions',
                                          'statement':'Exact public identifier matches were found in the checked SDN snapshot.',
                                          'meaning':'This is a signal for legal review of the regime, date, and network applicability. A counterparty match does not prove recipient control or provenance of all funds.',
                                          'evidence_ids':[eid]})
                report['summary']='Sanctions signals requiring review were detected. Overall AML risk is undetermined: applicability of the entry and provenance of specific funds are not yet confirmed.'
            if xml:
                report['limitations'].append('A local SDN snapshot was used: the time it was read does not confirm its currency at the decision date.')
        except (ValueError, TypeError) as error:
            source.update(status='unavailable',error=str(error))
            report['limitations'].append('The OFAC dataset could not be parsed. Sanctions status remains UNKNOWN.')
    else:
        report['limitations'].append('OFAC is unavailable. Source failure does not mean no matches exist.')
    report['sources'].append(source)
    (directory/'source.json').write_text(json.dumps(source,ensure_ascii=False,indent=2))
    from investigation_record import finalize_checks
    finalize_checks(report)


def _receipt_selection(report, txid):
    """Return exact normalized receipt events and observed non-transaction endpoints."""
    index = {node.get('id'): node for node in report.get('nodes', [])}
    events = [tx for tx in report.get('transactions', [])
              if txid and str(tx.get('txid', '')).lower() == txid.lower()]
    events.sort(key=lambda tx: (str(tx.get('event_locator', '')), str(tx.get('id', ''))))
    participants, recipients = set(), set()
    for tx in events:
        for endpoint in (tx.get('from'), tx.get('to')):
            node = index.get(endpoint, {})
            if endpoint and node.get('kind') in ('address', 'contract', 'cex', 'service', 'bridge'):
                participants.add(endpoint)
        recipient = tx.get('to')
        if recipient and index.get(recipient, {}).get('kind') in ('address', 'contract', 'cex', 'service', 'bridge'):
            recipients.add(recipient)
    return events, participants, recipients


def investigate_counterparties(report, directory, args, *, fetcher=None):
    """Validate and integrate bounded packets without inferring fund allocation."""
    from counterparties import investigate as rank
    from collection import Collector, btc_address, tron_address, xrpl, evm_history
    from argparse import Namespace
    from copy import deepcopy
    from identity import canonicalize_report
    canonicalize_report(report)
    root=directory/'counterparties'
    root.mkdir()
    index={n['id']:n for n in report.get('nodes',[])}
    addresses={n['id']:n.get('address',n['id']) for n in report.get('nodes',[])}
    investigation_depth=2 if args.mode=='deep' else 1
    calls=[]
    packets={'nodes': [], 'transactions': [], 'flows': [], 'sources': [], 'evidence': []}
    packet_ids={'nodes': set(), 'transactions': set(), 'flows': set(), 'sources': set(), 'evidence': set()}
    event_index={}
    def collect_counterparty(identifier, remaining_depth):
        address=addresses.get(identifier,identifier)
        target=root/str(len(calls)+1)
        target.mkdir()
        calls.append(address)
        replay = getattr(args, 'replay', None)
        c=Collector(target,max_requests=12,max_seconds=35,min_interval=0.2,
                    **({'opener': replay, 'sleep': lambda _: None} if replay else {}))
        result={'address':address,'status':'unavailable'}
        try:
            if args.network=='bitcoin':
                result.update(btc_address(c,address,1))
            elif args.network=='tron':
                result.update(tron_address(c,address,1))
            elif args.network=='xrpl':
                result.update(xrpl(c,Namespace(command='xrpl-account',address=address,max_pages=1)))
            else:
                result.update(evm_history(c,args.network,address,1))
            # Normalize each packet independently; never mix vault balances into subject flows.
            from normalize import normalize
            command={'bitcoin':'btc-address','tron':'tron-address','xrpl':'xrpl-account'}.get(args.network,'evm-address')
            result.update(command=command,chain=args.network)
            (target/'source.json').write_text(json.dumps({'sources':c.sources},ensure_ascii=False,indent=2))
            normalized=normalize(target,result)
            result['status']='ok'
            # Canonicalize within this packet before comparing it with known report events.
            canonical = canonicalize_report(deepcopy(normalized))
            namespace='CP'+str(len(calls))
            existing_ids={item.get('id') for kind in ('nodes','transactions','sources','evidence')
                          for item in report.get(kind,[]) if isinstance(item,dict)}
            while any(isinstance(value,str) and value.startswith(namespace+'-') for value in existing_ids):
                namespace+='X'
            remaps={kind:{} for kind in packets}
            for kind in packets:
                for item in canonical.get(kind,[]):
                    old=item.get('id')
                    if isinstance(old,str):
                        remaps[kind][old]=old if kind == 'nodes' else namespace+'-'+kind[0].upper()+'-'+old
            for item in canonical.get('nodes',[]):
                copied=dict(item)
                # Match canonical address identities, not packet-local/raw labels.
                known=next((n for n in report.get('nodes',[]) if n.get('kind') in ('address','contract','cex','service')
                            and n.get('chain')==copied.get('chain') and n.get('address')==copied.get('address')),None)
                old=copied.get('id')
                if known:
                    remaps['nodes'][old]=known['id']
                    addresses[known['id']]=known.get('address', known['id'])
                    addresses[old]=known.get('address', known['id'])
                    continue
                copied['id']=remaps['nodes'].get(old,old)
                copied['counterparty_depth']=investigation_depth-remaining_depth
                if copied['id'] not in packet_ids['nodes']:
                    packets['nodes'].append(copied); packet_ids['nodes'].add(copied['id'])
                addresses[copied['id']]=copied.get('address',copied['id'])
                index[copied['id']]=copied
                # Preserve raw and canonical identifiers as lookup aliases.
                addresses[old]=copied.get('address',old)
            for kind in ('sources','evidence'):
                for item in canonical.get(kind,[]):
                    copied=dict(item); old=copied.get('id')
                    if old not in remaps[kind]: continue
                    copied['id']=remaps[kind][old]
                    if kind=='evidence':
                        copied['source_id']=remaps['sources'].get(copied.get('source_id'),copied.get('source_id'))
                        copied['supporting_source_ids']=[remaps['sources'].get(x,x) for x in copied.get('supporting_source_ids',[])]
                        copied['semantic'] = {
                            'subjects': [{'object': address, 'network': args.network}],
                            'verification': 'observed_chain_response',
                            'limitations': ['Counterparty history only. No selected-receipt allocation or ownership proof.']}
                    copied['counterparty_depth']=investigation_depth-remaining_depth
                    packets[kind].append(copied); packet_ids[kind].add(copied['id'])
            added=[]
            for item in canonical.get('transactions',[]):
                copied=dict(item); old=copied.get('id')
                copied['from']=remaps['nodes'].get(copied.get('from'),copied.get('from'))
                copied['to']=remaps['nodes'].get(copied.get('to'),copied.get('to'))
                copied['source_id']=remaps['sources'].get(copied.get('source_id'),copied.get('source_id'))
                copied['supporting_source_ids']=[remaps['sources'].get(x,x) for x in copied.get('supporting_source_ids',[])]
                copied['evidence_ids']=[remaps['evidence'].get(x,x) for x in copied.get('evidence_ids',[])]
                copied['counterparty_depth']=investigation_depth-remaining_depth
                key=(copied.get('chain'),copied.get('txid'),copied.get('event_locator'),copied.get('from'),copied.get('to'),copied.get('asset'),copied.get('amount_raw'))
                prior=event_index.get(key)
                if prior is None:
                    prior=next((tx for tx in report.get('transactions',[]) if
                        (tx.get('chain'),tx.get('txid'),tx.get('event_locator'),tx.get('from'),tx.get('to'),tx.get('asset'),tx.get('amount_raw'))==key),None)
                if prior is not None:
                    # Keep the report unchanged until candidate validation succeeds.
                    copied['id'] = prior['id']
                    packets['transactions'].append(copied)
                    continue
                copied['id']=remaps['transactions'].get(old,old)
                added.append(copied); packets['transactions'].append(copied); packet_ids['transactions'].add(copied['id']); event_index[key]=copied
            for item in canonical.get('flows',[]):
                copied=dict(item)
                tx=next((t for t in added if t.get('id')==remaps['transactions'].get(item.get('transaction_id'))),None)
                if not tx: continue
                copied['transaction_id']=tx['id']; copied['id']='flow:'+tx['id']
                copied['from']=tx['from']; copied['to']=tx['to']
                copied['source_id']=tx['source_id']; copied['supporting_source_ids']=list(tx.get('supporting_source_ids',[]))
                copied['evidence_ids']=list(tx.get('evidence_ids',[])); copied['counterparty_depth']=tx['counterparty_depth']
                packets['flows'].append(copied); packet_ids['flows'].add(copied['id'])
            result['normalized_transactions']=added
        except Exception as error:
            result['status']='unavailable'
            result['error']=type(error).__name__
        (target/'result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
        (target/'source.json').write_text(json.dumps({'sources':c.sources},ensure_ascii=False,indent=2))
        return {'status':result['status'],'artifact':target.relative_to(directory).as_posix(),'source_count':len(c.sources),
                'transactions':result.get('normalized_transactions',[]),
                'remaining_depth':remaining_depth,'limitations':['Separate history packet; fund allocation and attribution require review.']}
    txid = getattr(args, 'txid', None)
    receipt_events, participants, receipt_participants = _receipt_selection(report, txid)
    event_times = sorted({tx.get('time') for tx in receipt_events if isinstance(tx.get('time'), str) and tx.get('time')})
    if txid and len(event_times) == 1:
        if getattr(args, 'receipt_time', None) and args.receipt_time != event_times[0]:
            report['limitations'].append('The supplied receipt time differs from the observed event time. Counterparty research uses the observed event time.')
        args.receipt_time = event_times[0]
    # A Bitcoin TXID has UTXO input/output edges around a transaction node.
    # Do not turn those pooled edges into an address-to-address allocation.
    eligible=[tx for tx in report.get('transactions',[]) if index.get(tx.get('from'),{}).get('kind') != 'transaction' and index.get(tx.get('to'),{}).get('kind') != 'transaction']
    if args.network=='bitcoin':
        report['limitations'].append('UTXO transaction nodes are not counterparties. Automatic Bitcoin counterparty expansion requires input/output allocation review and was not inferred from pooled transaction edges.')
    research_subject = (next(iter(receipt_participants)) if txid and len(receipt_participants) == 1 else
                        report.get('subject_node_id', report['subject']))
    if txid and len(receipt_participants) != 1:
        eligible = []
    investigation=rank(eligible,subject=research_subject,
                       depth=investigation_depth,max_counterparties=8 if args.mode=='deep' else 3,
                       max_requests=8 if args.mode=='deep' else 3,max_seconds=180 if args.mode=='deep' else 90,
                       collector=collect_counterparty,
                       receipt_txids=[args.txid] if getattr(args,'txid',None) else (),
                       receipt_time=getattr(args,'receipt_time',None),
                       is_cex=lambda a:index.get(a,{}).get('kind') in ('cex','service'),
                       shared_vaults=[n['id'] for n in index.values() if n.get('kind') in ('protocol_boundary','bridge')])
    investigation['coverage']={
        'discovered_count': investigation['discovered_count'],
        'sampling_used': investigation['sampling_used'],
        'checked_count': investigation['reviewed_count'],
        'failed_count': investigation['failure_count'],
        'limited_count': max(0, investigation['discovered_count']-investigation['collection_calls']),
        'remaining_questions': ['Do observed transfers represent the same economic funds?',
                               'Who controls each counterparty address?',
                               'Is the collected history complete for the declared range?']}
    # Make packet observations part of the normalized report with unique IDs.
    candidate=deepcopy(report)
    # Coalesce repeated normalized event evidence with existing canonical events.
    transactions=candidate.setdefault('transactions',[])
    for incoming in packets['transactions']:
        key=(incoming.get('chain'),incoming.get('txid'),incoming.get('event_locator'),incoming.get('from'),incoming.get('to'),incoming.get('asset'),incoming.get('amount_raw'))
        existing=next((tx for tx in transactions if
            (tx.get('chain'),tx.get('txid'),tx.get('event_locator'),tx.get('from'),tx.get('to'),tx.get('asset'),tx.get('amount_raw'))==key),None)
        if existing:
            for field in ('evidence_ids','supporting_source_ids'):
                existing.setdefault(field,[]).extend(x for x in incoming.get(field,[]) if x not in existing.get(field,[]))
        else:
            transactions.append(incoming)
    candidate.setdefault('nodes',[]).extend(node for node in packets['nodes'] if node.get('id') not in {n.get('id') for n in candidate['nodes']})
    candidate.setdefault('flows',[]).extend(packets['flows'])
    candidate.setdefault('sources',[]).extend(packets['sources'])
    candidate.setdefault('evidence',[]).extend(packets['evidence'])
    candidate['counterparty_investigation']=investigation
    from visual_analysis import enrich
    candidate = canonicalize_report(candidate)
    candidate = enrich(candidate)
    from review import validate
    from investigation_record import seal_observations
    if candidate.get('investigation'):
        seal_observations(candidate)
    validation_errors=validate(candidate)
    if validation_errors:
        investigation['packet_adoption']='rejected'
        investigation['validation_errors']=validation_errors
        def remove_unadopted_refs(rows):
            for row in rows:
                collected = row.get('collection', {})
                if 'transactions' in collected:
                    collected['transaction_count'] = len(collected.pop('transactions'))
                if row.get('investigation'):
                    remove_unadopted_refs(row['investigation'])
        remove_unadopted_refs(investigation['counterparties'])
    else:
        report.clear(); report.update(candidate)
        investigation['packet_adoption']='validated'
    report['counterparty_investigation']=investigation
    if txid:
        report['receipt_research'] = {
            'txid': txid,
            'selection': 'exact_txid_match',
            'selected_transfer_ids': [tx.get('id') for tx in receipt_events],
            'transfers': [{'id': tx.get('id'), 'event_locator': tx.get('event_locator'),
                           'from': tx.get('from'), 'to': tx.get('to'), 'asset': tx.get('asset'),
                           'amount_raw': tx.get('amount_raw'), 'decimals': tx.get('decimals'),
                           'time': tx.get('time'), 'evidence_ids': tx.get('evidence_ids', [])}
                          for tx in receipt_events],
            'participants': sorted(participants),
            'receipt_times': event_times,
            'receipt_time_selection': 'unique_observed_event_time' if len(event_times) == 1 else 'ambiguous' if event_times else 'not_observed',
            'receipt_participant_ids': sorted(receipt_participants),
            'participant_selection': 'unique' if len(receipt_participants) == 1 else 'ambiguous' if receipt_participants else 'none',
            'counterparty_collection': ('not_performed_utxo_boundary' if args.network == 'bitcoin' else
                                        'performed_for_unique_receipt_participant' if len(receipt_participants) == 1 else
                                        'not_performed_ambiguous_or_missing_participants'),
            'limitations': ['Observed transaction events do not identify the economic source or prove fund continuity.',
                            'No economic source-of-funds procedure was performed; status remains not_assessed.',
                            *(['Bitcoin UTXO inputs and outputs are separate boundaries; no input-to-output allocation or change was inferred.'] if args.network == 'bitcoin' else [])]
        }
        report['source_of_funds'].setdefault('limitations', []).extend(report['receipt_research']['limitations'])
        report['source_of_funds']['selected_transfer_ids'] = report['receipt_research']['selected_transfer_ids']
        if len(receipt_participants) != 1:
            report['limitations'].append('Receipt participant selection is ambiguous; participant counterparty collection was not performed.')
    report['limitations'].extend(investigation['limitations'])
    report['limitations'].append('Counterparty coverage: ' + json.dumps(investigation['coverage'], sort_keys=True))
    report['limitations'].append('Counterparty packets are bounded research leads, not verified source-of-funds paths. Deeper history requires agent review of each saved packet.')
    if args.goplus and args.network in ('ethereum','polygon','arbitrum','optimism','base'):
        from attribution import screen_goplus
        for i,row in enumerate(investigation['counterparties']):
            address=addresses.get(row['address'],row['address'])
            screen_goplus(report,root/('goplus-'+str(i)),address,args.network,source_id='GOPLUS-CP-'+str(i),
                          **({'fetcher': fetcher} if fetcher is not None else {}))


def collect_btc_ancestry(report, directory, *, mode='standard', replay=None):
    """Collect exact predecessor transactions. Never allocate input value to outputs."""
    import re
    from collection import Collector
    from normalize import Normalizer
    from native_tracing import adopt_packet
    from identity import canonicalize_report
    root = directory / 'predecessors'
    root.mkdir()
    collector = Collector(root, max_requests=40 if mode == 'deep' else 6,
                          max_seconds=90, min_interval=0.3,
                          **({'opener': replay, 'sleep': lambda _: None} if replay else {}))
    selected = str(report['subject']).lower()
    from heapq import heappush, heappop
    from source_of_funds import SHARED_BOUNDARIES
    nodes = {n['id']: n for n in report['nodes']}
    frontier, outcomes = [], []
    expanded = {selected}
    parents = {}
    depth_limit = 8 if mode == 'deep' else 2

    def enqueue(events, depth):
        for tx in events:
            match = re.fullmatch(r'([0-9a-fA-F]{64}):([0-9]+)', tx.get('previous_outpoint', ''))
            if match and tx.get('confirmed') is True:
                heappush(frontier, (-int(tx['amount_raw']), depth, tx['id'], match[1].lower(), int(match[2]), tx))

    enqueue([t for t in report['transactions'] if t['txid'].lower() == selected], 1)
    while frontier:
        _, depth, _, parent, index, child = heappop(frontier)
        outcome = {'txid': parent, 'depth': depth, 'outpoint': f'{parent}:{index}'}
        outcomes.append(outcome)
        if parent in expanded:
            outcome.update(status='not_queried', reason='already_expanded')
            continue
        if depth > depth_limit or nodes.get(child['from'], {}).get('kind') in SHARED_BOUNDARIES:
            outcome.update(status='not_queried', reason='depth_limit' if depth > depth_limit else 'shared_boundary')
            continue
        if parent not in parents:
            try:
                payload = collector.get(collect.BTC_URL + parent)
                collect.btc_transaction(json.dumps(payload).encode(), parent)
                source = collector.sources[-1]
                normalizer = Normalizer('bitcoin-mainnet')
                normalizer.btc(payload, source, (root / source['artifact']).resolve().as_uri())
                source.setdefault('scope', 'Exact Bitcoin predecessor transaction response.')
                for observation in normalizer.evidence:
                    observation['semantic'] = {'subjects': [{'object': parent, 'network': 'bitcoin-mainnet'}],
                                               'verification': 'observed_chain_response',
                                               'limitations': ['UTXO ancestry does not establish economic source.']}
                packet = {'nodes': list(normalizer.nodes.values()),
                          'transactions': list(normalizer.transactions.values()), 'flows': normalizer.flows,
                          'evidence': normalizer.evidence, 'sources': [source]}
                canonicalize_report(packet)
                parents[parent] = packet
            except (OSError, ValueError, TypeError) as error:
                reason = str(error) if 'budget exhausted' in str(error) else type(error).__name__
                outcome.update(status='unavailable', reason=reason)
                if 'budget exhausted' in reason:
                    for _, d, _, p, vout, _ in frontier:
                        outcomes.append({'txid': p, 'outpoint': f'{p}:{vout}', 'depth': d,
                                         'status': 'not_queried_budget', 'reason': reason})
                    break
                parents[parent] = None
                continue
        packet = parents[parent]
        valid = packet and any(t['event_locator'] == f'vout/{index}' and t['to'] == child['from']
                               and t['amount_raw'] == child['amount_raw'] and t['time'] <= child['time']
                               for t in packet['transactions'])
        if not valid:
            outcome.update(status='unresolved', reason='outpoint_not_verified')
            continue
        adopt_packet(report, packet, 'UPSTREAM-' + str(len(outcomes)))
        expanded.add(parent)
        enqueue(packet['transactions'], depth + 1)
        outcome['status'] = 'observed'
    (root / 'source.json').write_text(json.dumps({'sources': collector.sources}, indent=2) + '\n')
    report['upstream_collection'] = {'transactions': outcomes, 'max_requests': collector.max_requests, 'depth_limit': depth_limit,
                                     'limitations': ['Exact UTXO ancestry only. Inputs are not allocated to the selected output.']}
    report['limitations'].append('Bitcoin predecessor collection is bounded. Exact outpoints establish ancestry, not input-to-output value allocation or economic origin.')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--network',choices=['bitcoin','ethereum','polygon','arbitrum','optimism','base','tron','xrpl'], help='Required for ambiguous EVM addresses or transaction hashes.')
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--address');group.add_argument('--txid')
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--mode',choices=['standard','deep'],default='standard')
    parser.add_argument('--purpose', choices=['screening', 'source-of-funds'], help='Defaults to source-of-funds for TXIDs and screening for addresses.')
    parser.add_argument('--event-locator', help='Select an exact receipt log/output when a transaction contains multiple events.')
    parser.add_argument('--package', action='store_true', help='Create a portable evidence package after localized validation.')
    parser.add_argument('--pdf', action='store_true', help='Create Summary and Full PDF in the package; requires Python Playwright.')
    parser.add_argument('--max-pages',type=int,help='Override the bounded mode page limit (1..20).')
    parser.add_argument('--request-language',help='BCP 47 tag inferred by the agent from the current request.')
    parser.add_argument('--skip-cross-chain',action='store_true',help='Record protocol tracing as not queried.')
    parser.add_argument('--skip-counterparties',action='store_true',help='Record counterparty expansion as not queried.')
    parser.add_argument('--receipt-time',help='Timezone-aware receipt time for upstream research leads. This is not proof of fund continuity.')
    parser.add_argument('--blocks',type=int,default=5)
    parser.add_argument('--history',choices=['indexer','scan'],default='indexer')
    parser.add_argument('--resume',type=Path)
    parser.add_argument('--language',help='BCP 47 report language; required without presentation metadata.')
    parser.add_argument('--presentation',type=Path,help='Validated agent-authored language, ui and text catalog JSON.')
    parser.add_argument('--goplus',action='store_true',help='Opt-in public subject address security lookup.')
    parser.add_argument('--skip-sanctions',action='store_true',help='Leave sanctions UNKNOWN; explicitly record omission.')
    parser.add_argument('--ofac-xml',type=Path,help='Offline SDN snapshot; freshness is not assumed.')
    parser.add_argument('--replay', type=Path, help='Replay an HTTP manifest without live requests.')
    parser.add_argument('--document-extracts', type=Path, help='Local redacted document index for a private receipt report.')
    args=parser.parse_args(argv)
    if args.replay:
        from http_replay import HTTPReplay
        try:
            args.replay = HTTPReplay(args.replay)
        except (OSError, ValueError, KeyError, TypeError) as error:
            parser.error(str(error))
    if not args.network:
        identifier = args.address or ''
        if identifier.startswith(('1', '3', 'bc1', 'BC1')):
            args.network = 'bitcoin'
        elif identifier.startswith('T'):
            args.network = 'tron'
        elif identifier.startswith('r'):
            args.network = 'xrpl'
        else:
            parser.error('The public identifier does not uniquely identify a network. Supply --network; EVM addresses and bare transaction hashes are ambiguous.')
    args.purpose = args.purpose or ('source-of-funds' if args.txid else 'screening')
    if args.replay and args.ofac_xml:
        parser.error('Add the OFAC snapshot to the replay manifest instead of passing --ofac-xml.')
    if args.document_extracts and (args.purpose != 'source-of-funds' or not args.txid):
        parser.error('--document-extracts requires a receipt investigation.')
    if args.event_locator and not args.txid:
        parser.error('--event-locator requires --txid.')
    if args.purpose == 'source-of-funds' and not args.txid:
        parser.error('Select a transaction with --txid for receipt-specific source research.')
    if args.receipt_time:
        try:
            receipt = datetime.fromisoformat(args.receipt_time.replace('Z','+00:00'))
            if receipt.tzinfo is None:
                raise ValueError('Missing timezone.')
        except ValueError:
            parser.error('--receipt-time requires an ISO timestamp with a timezone.')
    if args.resume and args.txid:parser.error('--resume requires --address.')
    if args.resume and args.history=='scan':parser.error('--resume requires indexer history or a cursor-based network.')
    from localization import resolve_language
    presentation=json.loads(args.presentation.read_text()) if args.presentation else {}
    try:
        language=resolve_language(args.language, request=args.request_language, parameter=presentation.get('language'))
    except ValueError as error:
        parser.error(str(error))
    from collection import adaptive_history_bounds
    bounds=adaptive_history_bounds(args.mode)
    args.max_pages=args.max_pages or bounds['max_pages']
    prefix={'bitcoin':'btc','tron':'tron','xrpl':'xrpl'}.get(args.network,'evm')
    command=prefix+('-tx' if args.txid else '-account' if prefix=='xrpl' else '-address')
    public=args.txid or args.address
    # Validate with the collector parser before creating any output directory.
    collect_args=[command,'--txid' if args.txid else '--address',public,'--out',str(args.out/'collection')]
    if prefix=='evm':
        collect_args+=['--chain',args.network]
        if args.address:
            collect_args+=['--blocks',str(args.blocks),'--history',args.history,'--max-pages',str(args.max_pages),'--depth',args.mode]
            if args.resume:collect_args+=['--resume',str(args.resume)]
    elif args.address:
        collect_args+=['--max-pages',str(args.max_pages),'--depth',args.mode]
        if args.resume:collect_args+=['--resume',str(args.resume)]
    if not 1<=args.max_pages<=20 or not 1<=args.blocks<=50:
        parser.error('max-pages 1..20 and blocks 1..50 required.')
    # Reject malformed identifiers before creating a case; collectors remain
    # authoritative for network-specific syntax validation.
    import re
    if args.txid and not re.fullmatch(('0x' if prefix=='evm' else '')+r'[0-9a-fA-F]{64}', args.txid):
        parser.error('Invalid public transaction hash.')
    if args.address and not re.fullmatch(r'[A-Za-z0-9]{14,100}',args.address):
        parser.error('Invalid public address; provide no URLs, keys or seed phrases.')
    args.out.mkdir(parents=True,exist_ok=False)
    try:
        transport = {'opener': args.replay} if args.replay else {}
        fetcher = (lambda url, **_: collect.fetch(url, opener=args.replay, attempts=1)) if args.replay else None
        code=collect.main(collect_args, **transport)
        report=prepare(args.out/'collection',language)
        if code:
            report['limitations'].append('Primary collection is unavailable or incomplete. See collection/result.json and collection/source.json for source errors.')
        if prefix == 'evm' and args.address and args.history == 'indexer' and not os.environ.get('ETHERSCAN_API_KEY'):
            warning = 'EVM address history requires ETHERSCAN_API_KEY. Address-provider screening does not replace transaction or counterparty history.'
            report['limitations'].append(warning)
            print(warning, file=sys.stderr)
        if presentation:report['presentation']=presentation
        if not args.skip_cross_chain:
            from thorchain import discover
            discover(report,args.out/'thorchain',mode=args.mode, **transport)
        else:
            report['limitations'].append('Cross-chain protocol discovery was not queried.')
        if not args.skip_counterparties and (args.address or args.txid):
            investigate_counterparties(report,args.out,args,fetcher=fetcher)
        else:
            report['limitations'].append('Counterparty history expansion was not queried.')
        if report.get('protocol_actions'):
            from native_tracing import verify_native_actions
            verify_native_actions(report, args.out / 'native-tracing',
                                  max_requests=40 if args.mode == 'deep' else 16, **transport)
        if args.purpose == 'source-of-funds':
            if args.network == 'bitcoin':
                collect_btc_ancestry(report, args.out, mode=args.mode, replay=args.replay)
            from source_of_funds import analyze_receipt
            analyze_receipt(report, args.txid, selected_event=args.event_locator)
            if args.document_extracts:
                from receipt_documents import review_extracts
                review_extracts(report, json.loads(args.document_extracts.read_text(encoding='utf-8')),
                                args.out / 'private-documents')
        if args.goplus and prefix=='evm' and args.address:
            from attribution import screen_goplus
            screen_goplus(report,args.out/'goplus',args.address,args.network,
                          **({'fetcher': fetcher} if fetcher else {}))
        if args.skip_sanctions:
            report['limitations'].append('Sanctions sources were not queried (--skip-sanctions).')
        else:
            screen(report,args.out/'sanctions',args.ofac_xml,
                   response=fetcher(collect.OFAC_URL) if fetcher and not args.ofac_xml else None)
        from intelligence import screen_available
        screen_available(report, args.out/'intelligence', mode=args.mode,
                         **({'fetcher': fetcher} if fetcher else {}))
        report['language']=language
        from investigation_record import finalize_checks
        finalize_checks(report)
        from analyze import analyze
        (args.out/'collected-investigation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        report=analyze(report)
        if args.txid:
            matching = [a for a in report.get('protocol_actions', []) if a.get('execution') == 'observed_outbound'
                        and any(str(e.get('txID') or '').lower().removeprefix('0x') == args.txid.lower().removeprefix('0x')
                                for e in a.get('in', []) + a.get('out', []))]
            for action in matching:
                checks = [c for c in report.get('native_protocol_checks', [])
                          if c['protocol_action_id'] == action['id'] and c['status'] == 'matched']
                if {c['endpoint'] for c in checks} == {'in', 'out'}:
                    report['summary'] = ('THORChain records a link between this transaction and a transfer on another network. '
                                         'Native responses confirm a matching inbound and outbound transfer. '
                                         'The link does not establish the economic origin of the funds.')
                    break
        from investigation_depth import enrich_investigation
        report=enrich_investigation(report)
        selected_assessment = 'transaction_assessment' if args.txid else 'address_assessment'
        if report[selected_assessment]['risk'] == 'HIGH' and report['sanctions']['status'] == 'identifier_match':
            report['summary'] = 'The OFAC snapshot lists the requested address. The address requires sanctions review. The economic source remains unknown.'
        report['workflow_state']=('bounded_source_research_complete_economic_origin_unknown'
                                  if report.get('receipt_source_research', {}).get('status') == 'completed'
                                  else 'needs_economic_source_and_attribution_review')
        errors=validate(report)
        if errors:raise ValueError('\n'.join(errors))
        (args.out/'investigation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
        from localization import missing_localizations
        missing=missing_localizations(report,language)
        if missing:
            from localize_report import export_tasks
            task=args.out/'localization-task.json'
            task.write_text(json.dumps(export_tasks(report,language),ensure_ascii=False,indent=2)+'\n')
            print(json.dumps({'investigation':str((args.out/'investigation.json').resolve()),
                              'localization_task':str(task.resolve()),'language':language,
                              'workflow_state':'needs_agent_localization','missing_fields':len(missing)},ensure_ascii=False))
            return 3
        with (args.out/'report.html').open('x',encoding='utf-8') as output:output.write(render(report))
        package_path = None
        if args.package or args.pdf:
            from publish import publish
            package_path = args.out / 'evidence-package'
            publish(report, package_path, base_dir=args.out, pdf=args.pdf)
        print(json.dumps({'report':str((args.out/'report.html').resolve()),'package':str(package_path) if package_path else None,'collection_available':code==0,'risk':(report.get('transaction_assessment') if args.txid else report.get('address_assessment',{})).get('risk','UNKNOWN'),'workflow_state':report['workflow_state']},ensure_ascii=False))
        return 0
    except (OSError,ValueError,TypeError,KeyError) as error:
        print(str(error),file=sys.stderr)
        return 2


if __name__=='__main__':
    sys.exit(main())
