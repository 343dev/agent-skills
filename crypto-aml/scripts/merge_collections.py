#!/usr/bin/env python3
"""Merge verified collection observations, not assessments or economic provenance."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from collect import utc_now
from collection import EVM, HISTORY_ACTIONS, history_row
from prepare_report import ROOT, prepare
from review import validate


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest_rows(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


def indexer_pages(directory, report, result):
    """Bind successful pages to saved queries, independently of resume assertions."""
    pages = {}
    for source in report['sources']:
        meta = source.get('indexer')
        if not meta or source.get('status') not in ('ok', 'partial') or not source.get('artifact'):
            continue
        query = parse_qs(urlsplit(source['url']).query)
        for key, value in meta.items():
            if query.get(key) != [str(value)]:
                raise ValueError('Indexer URL and metadata disagree: ' + source['id'])
        stream = next((k for k, v in HISTORY_ACTIONS.items() if v == meta.get('action')), None)
        if stream is None or meta.get('module') != 'account' or meta.get('sort') != 'asc':
            raise ValueError('Unsupported indexer page scope.')
        start, end, size, page = (int(meta[k]) for k in ('startblock', 'endblock', 'offset', 'page'))
        address = str(meta['address']).lower()
        chain_id = EVM.get(result.get('chain'), (None,))[0]
        if (str(meta.get('chainid')) != str(chain_id) or address != str(result.get('address', '')).lower()
                or start < 0 or end < start or not 1 <= size <= 1000 or not 1 <= page <= 10000):
            raise ValueError('Indexer page differs from collection subject/network or has invalid bounds.')
        payload = read_json(directory / source['artifact'])  # prepare/normalize already verified bytes and path.
        rows = payload.get('result')
        if not (isinstance(rows, list) and (payload.get('status') == '1' or
                (payload.get('status') == '0' and payload.get('message') == 'No transactions found' and rows == []))):
            raise ValueError('Successful indexer source has an invalid envelope.')
        if len(rows) > size:
            raise ValueError('Oversize indexer page.')
        for row in rows:
            history_row(row, stream, address, start, end)
        scope = (str(chain_id), address, start, end, size)
        pages[source['id']] = (scope, stream, page, digest_rows(rows), len(rows))
    return pages


def coverage(inputs):
    """Prove page availability against cumulative checkpoints; never infer lifetime coverage."""
    groups = {}
    missing_state = False
    for directory, result, report, pages in inputs:
        for item in pages.values():
            scope, stream, page, digest, count = item
            group = groups.setdefault(scope, {'pages': {}, 'states': []})
            key = (stream, page)
            if key in group['pages'] and group['pages'][key] != (digest, count):
                raise ValueError('Conflicting observations of the same indexer page.')
            group['pages'][key] = (digest, count)
        path = directory / 'resume.json'
        if not path.exists():
            missing_state = True
            continue
        state = read_json(path)
        s = state.get('scope', {})
        if (state.get('version') != 1 or s.get('provider') != 'etherscan-v2'
                or set(state.get('streams', {})) != set(HISTORY_ACTIONS)):
            raise ValueError('Invalid resume checkpoint.')
        scope = (str(s.get('chain_id')), s.get('address'), s.get('start_block'), state.get('end_block'), s.get('page_size'))
        if (scope[0] != str(EVM.get(result.get('chain'), (None,))[0])
                or scope[1] != str(result.get('address', '')).lower()
                or type(scope[2]) is not int or scope[2] < 0 or type(scope[3]) is not int or scope[3] < scope[2]
                or type(scope[4]) is not int or not 1 <= scope[4] <= 1000):
            raise ValueError('Resume checkpoint scope mismatch.')
        if any(p[0] != scope for p in pages.values()):
            raise ValueError('Resume checkpoint differs from saved page scope.')
        for cursor in state['streams'].values():
            hashes = cursor.get('page_hashes')
            if (type(cursor.get('next_page')) is not int or not 1 <= cursor['next_page'] <= 10001
                    or type(cursor.get('exhausted')) is not bool or not isinstance(hashes, list)
                    or len(hashes) != cursor['next_page'] - 1
                    or any(not isinstance(h, str) or len(h) != 64 or any(c not in '0123456789abcdef' for c in h) for h in hashes)):
                raise ValueError('Invalid resume cursor.')
        groups.setdefault(scope, {'pages': {}, 'states': []})['states'].append(state)
    details = []
    for scope, group in groups.items():
        streams = {}
        for name in HISTORY_ACTIONS:
            cursors = [s['streams'][name] for s in group['states']]
            longest = max(cursors, key=lambda c: c['next_page'], default=None)
            hashes = longest['page_hashes'] if longest else []
            for cursor in cursors:
                n = len(cursor['page_hashes'])
                if cursor['page_hashes'] != hashes[:n] or (cursor['exhausted'] and n != len(hashes)):
                    raise ValueError('Inconsistent resume chain.')
            observed = {p: v for (stream, p), v in group['pages'].items() if stream == name}
            for page, (digest, count) in observed.items():
                if longest and (page > len(hashes) or hashes[page - 1] != digest):
                    raise ValueError('Saved page does not match cumulative resume hashes.')
                if count < scope[4] and any(p > page for p in observed):
                    raise ValueError('Saved pages continue after source exhaustion.')
            expected_pages = len(hashes) if longest else max(observed, default=0)
            missing = [p for p in range(1, expected_pages + 1) if p not in observed]
            proven = bool(longest and hashes and not missing and longest['exhausted']
                          and observed[len(hashes)][1] < scope[4]
                          and all(observed[p][1] == scope[4] for p in range(1, len(hashes))))
            streams[name] = {'history_status': 'exhausted_for_source' if proven else 'partial',
                             'observed_pages': sorted(observed), 'missing_pages': missing,
                             'checkpoint_pages': len(hashes), 'checkpoint_exhausted': longest['exhausted'] if longest else None}
        details.append({'chain_id': scope[0], 'address': scope[1], 'block_range': list(scope[2:4]),
                        'page_size': scope[4], 'streams': streams})
    exhausted = bool(details and not missing_state and all(
        s['history_status'] == 'exhausted_for_source' for g in details for s in g['streams'].values()))
    return {'history_status': 'exhausted_for_source' if exhausted else 'partial',
            'complete': False, 'indexer_ranges': details,
            'reason': 'Only saved observations are merged. Verified source exhaustion is restricted to each declared range/endpoint; lifetime completeness is not established.',
            'inputs': [{'directory': str(d), 'coverage': r.get('collection_coverage', {}),
                        'is_resume_delta': result.get('is_resume_delta', False)} for d, result, r, _ in inputs]}


def merge(directories, language):
    """Return a fresh investigation report. Inputs and upstream APIs remain unchanged."""
    if not isinstance(language, str) or not language.strip():
        raise ValueError('An explicit report language is required.')
    directories = [Path(d).resolve() for d in directories]
    if not directories or len(set(directories)) != len(directories):
        raise ValueError('Provide one or more distinct collection directories.')
    inputs = []
    for directory in directories:
        result = read_json(directory / 'result.json')
        report = prepare(directory, language)
        if any('not normalized:' in note for note in report['limitations']):
            raise ValueError('A response could not be normalized; resolve it before merging.')
        inputs.append((directory, result, report, indexer_pages(directory, report, result)))
    first = inputs[0][2]
    def subject_key(report):
        subject = report['subject']
        return subject.lower() if report['network'].split('-')[0] in EVM else subject
    for _, result, report, _ in inputs:
        if (report['network'] != first['network'] or subject_key(report) != subject_key(first)
                or result.get('command') != inputs[0][1].get('command')):
            raise ValueError('Collections must have the same subject, network and command.')
    out = read_json(ROOT / 'assets/report-template.json')
    out.update(case_id='merged-collections', reported_at=utc_now(), subject=first['subject'], network=first['network'],
               language=language, content_language='en', nodes=[], transactions=[],
               scope='Union of verified saved collection observations. No merged assessment.',
               summary='Observed transfers only. AML risk and economic provenance remain unassessed.',
               recommendations=['Review missing pages and provider scope before using totals; perform sanctions, attribution and Source of Funds review separately.'],
               stop_reason='Saved collections merged; independent assessment and coverage review are required.')
    out['collection_coverage'] = coverage(inputs)
    indexed_keys, canonical_keys = set(), set()
    for _, _, report, _ in inputs:
        for tx in report['transactions']:
            if tx['asset'].startswith(('erc20:', 'trc20:')):
                key = (tx['chain'], tx['txid'], tx['asset'])
                (indexed_keys if tx.get('edge_semantics') == 'indexed_token_event' else canonical_keys).add(key)
    if indexed_keys & canonical_keys:
        raise ValueError('Ambiguous indexed token overlap with canonical events; retain one evidence representation.')
    transactions, nodes, ambiguous = {}, {}, {}
    for number, (directory, _, report, pages) in enumerate(inputs, 1):
        prefix = f'C{number}-'
        smap = {s['id']: prefix + s['id'] for s in report['sources']}
        emap = {e['id']: prefix + e['id'] for e in report['evidence']}
        def remap(item):
            item = copy.deepcopy(item)
            if 'source_id' in item:
                item['source_id'] = smap[item['source_id']]
            for key, mapping in (('supporting_source_ids', smap), ('evidence_ids', emap)):
                if key in item:
                    item[key] = [mapping[v] for v in item[key]]
            return item
        for source in report['sources']:
            item = copy.deepcopy(source)
            item.update(id=smap[source['id']], collection_directory=str(directory))
            if item.get('artifact'):
                item['artifact'] = (directory / item['artifact']).as_uri()
            # Per-run exhaustion can refer to missing earlier evidence, not this union.
            item['history'] = {'reached_end': None, 'reason': 'See merged collection_coverage; per-run metadata is not proof of available prior pages.'}
            out['sources'].append(item)
        for evidence in report['evidence']:
            item = remap(evidence)
            item['id'] = emap[evidence['id']]
            out['evidence'].append(item)
        for node in report['nodes']:
            if node['id'] in nodes and nodes[node['id']] != node:
                raise ValueError('Conflicting node observations.')
            nodes[node['id']] = node
        for original in report['transactions']:
            tx = remap(original)
            if tx.get('edge_semantics') == 'indexed_token_event':
                # A provider row is NOT a canonical log. Only identical saved pages
                # and row positions can be safely deduplicated without event indexes.
                source = next(s for s in report['sources'] if s['id'] == original['source_id'])
                page = pages.get(original['source_id'])
                identity = page[:4] if page else ('artifact', source['sha256'])
                identity = json.dumps(identity, sort_keys=True)
                row_index = original['event_locator'].rsplit('/', 1)[-1]
                key = (tx['chain'], tx['txid'], tx['asset'])
                if key in ambiguous and ambiguous[key] != identity:
                    raise ValueError('Ambiguous indexed token overlap: obtain canonical event indexes or non-overlapping evidence.')
                ambiguous[key] = identity
                locator = 'observed-row/' + hashlib.sha256(identity.encode()).hexdigest() + '/' + row_index
                tx.update(event_locator=locator, id=tx['chain'] + ':' + tx['txid'] + ':' + locator)
            ident = tx['id']
            ignored = {'source_id', 'supporting_source_ids', 'evidence_ids', 'symbol', 'amount_basis', 'edge_semantics', 'explorer_url'}
            if ident in transactions:
                old = transactions[ident]
                if {k: v for k, v in old.items() if k not in ignored} != {k: v for k, v in tx.items() if k not in ignored}:
                    raise ValueError('Conflicting transfer observations: ' + ident)
                old['evidence_ids'] = list(dict.fromkeys(old['evidence_ids'] + tx['evidence_ids']))
                old['supporting_source_ids'] = list(dict.fromkeys(old.get('supporting_source_ids', []) + [tx['source_id']] + tx.get('supporting_source_ids', [])))
            else:
                transactions[ident] = tx
        out['limitations'].extend(report['limitations'])
    out['nodes'] = list(nodes.values())
    out['transactions'] = list(transactions.values())
    out['flows'] = [{**tx, 'id': 'flow:' + tx['id'], 'transaction_id': tx['id'],
                     'relation': 'onchain', 'fund_continuity': 'unknown'} for tx in out['transactions']]
    out['limitations'] = list(dict.fromkeys(out['limitations'] + [
        'Assessments, screening results, findings and attribution are not merged. Review the combined dataset separately.',
        'Resume checkpoints are unauthenticated local metadata. Cumulative hashes are checked against saved pages; missing pages remain partial.',
        'Indexed token row IDs identify observations, not canonical execution events. Ambiguous overlapping token observations are rejected.',
        'No missing transfers, ownership, input/output allocations, economic continuity or lifetime completeness are inferred.']))
    errors = validate(out)
    if errors:
        raise ValueError('\n'.join(errors))
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collection', action='append', type=Path, required=True, help='Repeat for each original evidence directory.')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--language', required=True, help='Resolved BCP 47 report language; generated content remains English until localized.')
    args = parser.parse_args(argv)
    report = merge(args.collection, args.language)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, ensure_ascii=False, indent=2)
    print(args.output.resolve())


if __name__ == '__main__':
    main()
