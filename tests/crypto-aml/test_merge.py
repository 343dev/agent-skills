"""Independent synthetic saved artifacts; no shared fixture modules or network."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlencode

SCRIPTS = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from merge_collections import merge
from review import validate

ADDRESS = '0x' + 'a' * 40
OTHER = '0x' + 'b' * 40
ACTIONS = {'native': 'txlist', 'erc20': 'tokentx', 'internal': 'txlistinternal'}


def row(n=1, **extra):
    return {'hash': '0x' + f'{n:064x}', 'from': ADDRESS, 'to': OTHER,
            'blockNumber': '5', 'timeStamp': '1700000000', 'value': '9007199254740993',
            'isError': '0', 'txreceipt_status': '1', **extra}


def digest(rows):
    return hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()


class MergeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def save(self, path, value):
        path.write_text(json.dumps(value), encoding='utf-8')

    def collection(self, name, pages, *, prior=None, size=1, delta=False):
        directory = self.root / name
        directory.mkdir()
        state = copy.deepcopy(prior) if prior else {
            'version': 1, 'scope': {'provider': 'etherscan-v2', 'chain_id': 1, 'address': ADDRESS,
                                   'start_block': 0, 'page_size': size}, 'end_block': 10,
            'streams': {s: {'next_page': 1, 'exhausted': False, 'page_hashes': []} for s in ACTIONS}}
        sources = []
        for stream, page, rows in pages:
            query = {'chainid': 1, 'module': 'account', 'action': ACTIONS[stream], 'address': ADDRESS,
                     'startblock': 0, 'endblock': 10, 'sort': 'asc', 'page': page, 'offset': size}
            payload = {'status': '1' if rows else '0', 'message': 'OK' if rows else 'No transactions found', 'result': rows}
            body = json.dumps(payload).encode()
            artifact = f'raw-{len(sources)}.json'
            (directory / artifact).write_bytes(body)
            sources.append({'url': 'https://api.etherscan.io/v2/api?' + urlencode(query),
                            'retrieved_at': '2026-01-01T00:00:00Z', 'status': 'ok',
                            'artifact': artifact, 'sha256': hashlib.sha256(body).hexdigest(),
                            'bytes': len(body), 'indexer': query})
            cursor = state['streams'][stream]
            self.assertEqual(page, cursor['next_page'])
            cursor['next_page'] += 1
            cursor['page_hashes'].append(digest(rows))
            cursor['exhausted'] = len(rows) < size
        self.save(directory / 'source.json', {'sources': sources})
        self.save(directory / 'resume.json', state)
        self.save(directory / 'result.json', {
            'command': 'evm-address', 'chain': 'ethereum', 'address': ADDRESS,
            'block_range': [0, 10], 'history_status': 'exhausted_for_source' if all(c['exhausted'] for c in state['streams'].values()) else 'partial',
            'is_resume_delta': delta, 'coverage': 'Synthetic frozen-range history.',
            'streams': {s: {'history_status': 'exhausted_for_source' if c['exhausted'] else 'partial',
                            'next_page': c['next_page']} for s, c in state['streams'].items()}})
        return directory, state

    def chain(self):
        first, state = self.collection('first', [('native', 1, [row()]), ('erc20', 1, []), ('internal', 1, [])])
        second, _ = self.collection('second', [('native', 2, [])], prior=state, delta=True)
        return first, second

    def test_resume_union_proves_only_range_exhaustion_and_is_read_only(self):
        first, second = self.chain()
        before = {p: p.read_bytes() for d in (first, second) for p in d.iterdir()}
        report = merge([second, first], 'ru')
        self.assertEqual(validate(report), [])
        self.assertEqual(len(report['transactions']), 1)
        self.assertEqual(report['transactions'][0]['amount_raw'], '9007199254740993')
        self.assertEqual(report['language'], 'ru')
        self.assertEqual(report['content_language'], 'en')
        self.assertEqual(report['collection_coverage']['history_status'], 'exhausted_for_source')
        self.assertFalse(report['collection_coverage']['complete'])
        self.assertFalse(report['address_assessment']['assessed'])
        self.assertFalse(report['transaction_assessment']['assessed'])
        self.assertEqual(report['sanctions']['status'], 'UNKNOWN')
        self.assertEqual(report['findings'], [])
        self.assertEqual(before, {p: p.read_bytes() for p in before})
        for source in report['sources']:
            self.assertTrue(source['artifact'].startswith('file:'))
            self.assertIn('sha256', source)
            self.assertIsNone(source['history']['reached_end'])

    def test_delta_alone_never_invents_missing_events(self):
        _, delta = self.chain()
        report = merge([delta], 'en')
        self.assertEqual(report['transactions'], [])
        coverage = report['collection_coverage']
        self.assertEqual(coverage['history_status'], 'partial')
        streams = coverage['indexer_ranges'][0]['streams']
        self.assertEqual(streams['native']['missing_pages'], [1])
        self.assertEqual(streams['erc20']['missing_pages'], [1])

    def test_overlap_keeps_all_provenance_and_remaps_references(self):
        first, _ = self.collection('a', [('native', 1, [row()])])
        second, _ = self.collection('b', [('native', 1, [row()])])
        report = merge([first, second], 'en')
        self.assertEqual(len(report['transactions']), 1)
        tx = report['transactions'][0]
        self.assertEqual(tx['evidence_ids'], ['C1-N1', 'C2-N1'])
        self.assertIn('C2-S1', tx['supporting_source_ids'])
        self.assertEqual(report['flows'][0]['evidence_ids'], tx['evidence_ids'])
        self.assertEqual({s['id'] for s in report['sources']}, {'C1-S1', 'C2-S1'})
        self.assertEqual(len(report['evidence']), 4)
        self.assertEqual(validate(report), [])

    def test_conflicting_pages_and_canonical_transfers_rejected(self):
        first, _ = self.collection('a', [('native', 1, [row()])])
        second, _ = self.collection('b', [('native', 1, [row(value='2')])])
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            merge([first, second], 'en')
        # Different range/page identity must still reject conflicting event values.
        for path in (second / 'resume.json',):
            path.unlink()
        log = json.loads((second / 'source.json').read_text())
        log['sources'][0]['indexer']['endblock'] = 11
        log['sources'][0]['url'] = 'https://api.etherscan.io/v2/api?' + urlencode(log['sources'][0]['indexer'])
        self.save(second / 'source.json', log)
        with self.assertRaisesRegex(ValueError, 'Conflicting transfer'):
            merge([first, second], 'en')

    def test_wrong_subject_network_command(self):
        first, second = self.chain()
        original = json.loads((second / 'result.json').read_text())
        for changes in ({'address': OTHER}, {'chain': 'base'}, {'command': 'evm-tx'}):
            self.save(second / 'result.json', {**original, **changes})
            with self.assertRaises(ValueError):
                merge([first, second], 'en')

    def test_bad_hash_size_and_path_are_verified_by_normalize(self):
        first, _ = self.collection('a', [('native', 1, [row()])])
        log = json.loads((first / 'source.json').read_text())
        for field, value in (('sha256', '0' * 64), ('bytes', 1), ('artifact', '../outside.json')):
            changed = copy.deepcopy(log)
            changed['sources'][0][field] = value
            self.save(first / 'source.json', changed)
            with self.assertRaises((ValueError, OSError)):
                merge([first], 'en')
        self.save(first / 'source.json', log)
        raw = first / log['sources'][0]['artifact']
        external = self.root / 'external.json'
        external.write_bytes(raw.read_bytes())
        raw.unlink()
        raw.symlink_to(external)
        with self.assertRaises(ValueError):
            merge([first], 'en')

    def test_resume_hash_fork_and_query_mismatch_rejected(self):
        first, second = self.chain()
        state = json.loads((second / 'resume.json').read_text())
        state['streams']['native']['page_hashes'][0] = '0' * 64
        self.save(second / 'resume.json', state)
        with self.assertRaisesRegex(ValueError, 'resume chain'):
            merge([first, second], 'en')
        log = json.loads((first / 'source.json').read_text())
        log['sources'][0]['url'] = log['sources'][0]['url'].replace('page=1', 'page=2')
        self.save(first / 'source.json', log)
        with self.assertRaisesRegex(ValueError, 'URL'):
            merge([first], 'en')

    def test_missing_checkpoint_is_partial(self):
        first, second = self.chain()
        (first / 'resume.json').unlink()
        report = merge([first, second], 'en')
        self.assertEqual(report['collection_coverage']['history_status'], 'partial')

    def test_tokens_same_saved_page_dedup_without_collapsing_rows(self):
        token = row(contractAddress='0x' + 'c' * 40, tokenDecimal='6')
        a, _ = self.collection('a', [('erc20', 1, [token, token])], size=2)
        b, _ = self.collection('b', [('erc20', 1, [token, token])], size=2)
        report = merge([a, b], 'en')
        self.assertEqual(len(report['transactions']), 2)
        self.assertEqual(len(report['flows']), 2)
        self.assertTrue(all(len(t['evidence_ids']) == 2 for t in report['transactions']))
        self.assertEqual(validate(report), [])

    def test_ambiguous_tokens_different_pages_are_rejected(self):
        token = row(contractAddress='0x' + 'c' * 40, tokenDecimal='6')
        a, state = self.collection('a', [('erc20', 1, [token])])
        b, _ = self.collection('b', [('erc20', 2, [token])], prior=state, delta=True)
        with self.assertRaisesRegex(ValueError, 'Ambiguous indexed token'):
            merge([a, b], 'en')

    def test_two_events_different_transactions_are_not_collapsed(self):
        a, state = self.collection('a', [('native', 1, [row(1)])])
        b, _ = self.collection('b', [('native', 2, [row(2)])], prior=state, delta=True)
        self.assertEqual(len(merge([a, b], 'en')['transactions']), 2)

    def test_non_indexer_bitcoin_merge_is_partial_and_keeps_utxo_edges(self):
        directories = []
        for name in ('btc-a', 'btc-b'):
            directory = self.root / name
            directory.mkdir()
            tx = {'txid': 'd' * 64, 'status': {'confirmed': True, 'block_time': 1700000000},
                  'vin': [{'txid': 'e' * 64, 'vout': 0, 'prevout': {'scriptpubkey_address': 'sender', 'value': 12}}],
                  'vout': [{'scriptpubkey_address': 'recipient', 'value': 10}]}
            body = json.dumps(tx).encode()
            (directory / 'raw.json').write_bytes(body)
            self.save(directory / 'source.json', {'url': 'https://example.invalid/tx/' + tx['txid'],
                      'retrieved_at': '2026-01-01T00:00:00Z', 'status': 'ok', 'artifact': 'raw.json',
                      'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body)})
            self.save(directory / 'result.json', {'command': 'btc-tx', 'chain': 'bitcoin-mainnet', 'txid': tx['txid']})
            directories.append(directory)
        report = merge(directories, 'en')
        self.assertEqual(report['network'], 'bitcoin-mainnet')
        self.assertEqual(len(report['transactions']), 2)
        self.assertEqual(report['collection_coverage']['history_status'], 'partial')
        self.assertTrue(all(len(t['evidence_ids']) == 2 for t in report['transactions']))
        self.assertTrue(all(f['fund_continuity'] == 'unknown' for f in report['flows']))
        self.assertEqual(validate(report), [])

    def test_exhaustion_claim_without_short_terminal_page_is_partial(self):
        a, state = self.collection('a', [('native', 1, [row()]), ('erc20', 1, []), ('internal', 1, [])])
        state['streams']['native']['exhausted'] = True
        self.save(a / 'resume.json', state)
        self.assertEqual(merge([a], 'en')['collection_coverage']['history_status'], 'partial')

    def test_invalid_row_is_not_silently_dropped(self):
        a, _ = self.collection('a', [('native', 1, [row(value='invalid')])])
        with self.assertRaisesRegex(ValueError, 'could not be normalized'):
            merge([a], 'en')

    def test_duplicate_directory_and_empty_language_rejected(self):
        a, _ = self.collection('a', [('native', 1, [row()])])
        for directories, language in (([a, a], 'en'), ([], 'en'), ([a], '')):
            with self.assertRaises(ValueError):
                merge(directories, language)

    def test_cli_requires_language_writes_valid_json_and_no_overwrite(self):
        a, b = self.chain()
        output = self.root / 'report.json'
        args = [sys.executable, str(SCRIPTS / 'merge_collections.py'), '--collection', str(a),
                '--collection', str(b), '--output', str(output)]
        self.assertNotEqual(subprocess.run(args, capture_output=True).returncode, 0)
        self.assertFalse(output.exists())
        run = subprocess.run(args + ['--language', 'en'], capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(validate(json.loads(output.read_text())), [])
        original = output.read_bytes()
        self.assertNotEqual(subprocess.run(args + ['--language', 'en'], capture_output=True).returncode, 0)
        self.assertEqual(output.read_bytes(), original)


if __name__ == '__main__':
    unittest.main()
