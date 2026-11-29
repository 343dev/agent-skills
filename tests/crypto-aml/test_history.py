"""Offline indexer fixtures, not live-provider success claims."""
import io
import json
import os
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'))
import collect
import collection as m
from normalize import normalize, Normalizer
from test_collection import HTTPFixtures, HASH, XRP, TRON, xrp_row

ADDRESS = '0x' + 'a' * 40
OTHER = '0x' + 'b' * 40
CONTRACT = '0x' + 'c' * 40
EMPTY = {'status': '0', 'message': 'No transactions found', 'result': []}


def row(n=0, **extra):
    return {'hash': '0x' + f'{n:064x}', 'from': ADDRESS, 'to': OTHER,
            'blockNumber': '5', 'timeStamp': '1700000000', 'value': '9007199254740993',
            'isError': '0', 'txreceipt_status': '1', **extra}


def page(*rows):
    return {'status': '1', 'message': 'OK', 'result': list(rows)}


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)

    def collector(self, *values, name='run'):
        out = self.path / name
        out.mkdir()
        http = HTTPFixtures(*values)
        sleeps = []
        return m.Collector(out, opener=http, sleep=sleeps.append), http, sleeps

    def history(self, c, **kwargs):
        return m.evm_history(c, 'ethereum', ADDRESS, end_block=10, api_key='fixture-secret', **kwargs)

    def test_streams_preserve_semantics_exact_amount_and_normalization(self):
        token = row(1, contractAddress=CONTRACT, tokenDecimal='6', statusRep='2')
        internal = row(2, traceId='0_1', type='call')
        c, http, _ = self.collector(page(row()), page(token), page(internal))
        result = self.history(c)
        self.assertEqual(result['history_status'], 'exhausted_for_source')
        result.update(command='evm-address', chain='ethereum', address=ADDRESS)
        (c.out / 'source.json').write_text(json.dumps({'sources': c.sources}))
        normalized = normalize(c.out, result)
        self.assertEqual(len(normalized['transactions']), 3)
        self.assertEqual({t['amount_raw'] for t in normalized['transactions']}, {'9007199254740993'})
        self.assertEqual({t['asset'] for t in normalized['transactions']}, {'native:ETH', 'erc20:' + CONTRACT})
        self.assertTrue(any(t['event_locator'] == 'trace/0_1' for t in normalized['transactions']))
        self.assertEqual([parse_qs(urlparse(r.full_url).query)['action'][0] for r in http.requests], list(m.HISTORY_ACTIONS.values()))
        self.assertNotIn('fixture-secret', json.dumps(c.sources))
        self.assertNotIn('fixture-secret', (c.out / 'resume.json').read_text())
        self.assertTrue(all(r.data is None for r in http.requests))

    def test_resume_is_delta_same_snapshot_and_scope_validated(self):
        c, _, _ = self.collector(page(row()), EMPTY, EMPTY)
        result = self.history(c, page_size=1, pages=1)
        self.assertEqual(result['history_status'], 'partial')
        c2, http, _ = self.collector(EMPTY, name='resumed')
        resumed = self.history(c2, page_size=1, resume=c.out / 'resume.json')
        self.assertTrue(resumed['is_resume_delta'])
        self.assertEqual(resumed['streams']['native']['records'], [])
        self.assertEqual(resumed['history_status'], 'exhausted_for_source')
        query = parse_qs(urlparse(http.requests[0].full_url).query)
        self.assertEqual((query['page'], query['endblock']), (['2'], ['10']))
        c3, http3, _ = self.collector(name='wrong')
        with self.assertRaisesRegex(collect.DataError, 'scope'):
            self.history(c3, page_size=2, resume=c.out / 'resume.json')
        self.assertFalse(http3.requests)

    def test_application_retry_and_failure_preserve_checkpoint(self):
        rate = {'status': '0', 'message': 'NOTOK', 'result': 'Max rate limit reached'}
        c, http, sleeps = self.collector(rate, page(row()), rate, rate, rate, EMPTY, EMPTY)
        result = self.history(c, page_size=1, pages=2)
        self.assertEqual(len(http.requests), 7)
        self.assertEqual(result['streams']['native']['history_status'], 'partial')
        state = json.loads((c.out / 'resume.json').read_text())
        self.assertEqual(state['streams']['native']['next_page'], 2)
        self.assertEqual(sum(s['status'] == 'unavailable' for s in c.sources), 4)
        self.assertIn(2, sleeps)

    def test_missing_key_and_denial_never_trigger_rpc_scan(self):
        c, http, _ = self.collector()
        with self.assertRaisesRegex(collect.DataError, 'ETHERSCAN_API_KEY'):
            m.evm_history(c, 'base', ADDRESS, api_key='')
        self.assertFalse(http.requests)
        denial = {'status': '0', 'message': 'NOTOK', 'result': 'Missing/Invalid API Key'}
        c2, http2, _ = self.collector(denial, denial, denial, name='denied')
        result = self.history(c2)
        self.assertEqual(result['collection_status'], 'unavailable')
        self.assertEqual(len(http2.requests), 3)
        self.assertEqual({v['history_status'] for v in result['streams'].values()}, {'unavailable'})

    def test_repeated_page_and_invalid_rows_do_not_advance_cursor(self):
        c, _, _ = self.collector(page(row()), page(row()), EMPTY, EMPTY)
        result = self.history(c, page_size=1, pages=2)
        self.assertIn('Repeated', result['streams']['native']['error'])
        self.assertEqual(result['streams']['native']['next_page'], 2)
        c2, _, _ = self.collector(page(row(blockNumber='11')), EMPTY, EMPTY, name='invalid')
        result = self.history(c2)
        self.assertEqual(result['streams']['native']['history_status'], 'unavailable')
        self.assertEqual(result['streams']['native']['next_page'], 1)

    def test_freeze_height_once_no_per_transaction_rpc(self):
        from test_collection import rpc
        c, http, _ = self.collector(rpc('0x1'), rpc('0xa'), EMPTY, EMPTY, EMPTY)
        result = m.evm_history(c, 'ethereum', ADDRESS, api_key='fixture')
        self.assertEqual(result['block_range'], [0, 10])
        self.assertEqual(len(http.requests), 5)
        self.assertEqual([json.loads(r.data)['method'] for r in http.requests[:2]], ['eth_chainId', 'eth_blockNumber'])

    def test_run_failure_writes_state_raw_and_explicit_status(self):
        denial = {'status': '0', 'message': 'NOTOK', 'result': 'Invalid API Key'}
        args = Namespace(command='evm-address', chain='ethereum', address=ADDRESS,
                         history='indexer', end_block=10, out=self.path / 'cli')
        with patch.dict(os.environ, {'ETHERSCAN_API_KEY': 'fixture-secret'}), redirect_stdout(io.StringIO()):
            self.assertEqual(m.run(args, opener=HTTPFixtures(denial, denial, denial), sleep=lambda _: None), 2)
        result = json.loads((args.out / 'result.json').read_text())
        self.assertEqual(result['status'], 'unavailable')
        self.assertTrue((args.out / 'resume.json').exists())
        self.assertEqual(len(result['observations']), 3)

    def test_provider_window_cap_is_not_complete(self):
        c, _, _ = self.collector(*([page(*[row(i) for i in range(1000)])] + [EMPTY, EMPTY]))
        # A valid state at page 11 cannot exceed the conservative 10000-row cap.
        scope = {'provider': 'etherscan-v2', 'chain_id': 1, 'address': ADDRESS, 'start_block': 0, 'page_size': 1000}
        streams = {name: {'next_page': 11, 'exhausted': False, 'page_hashes': ['a' * 64] * 10} for name in m.HISTORY_ACTIONS}
        state = c.out / 'input.json'
        state.write_text(json.dumps({'version': 1, 'scope': scope, 'end_block': 10, 'streams': streams}))
        result = self.history(c, page_size=1000, resume=state)
        self.assertEqual(result['history_status'], 'partial')
        self.assertEqual(result['streams']['native']['limit_reason'], 'provider_window_cap')
        self.assertFalse(c.sources)

    def test_failed_values_and_nft_semantics(self):
        source = {'id': 'S1', 'retrieved_at': 'fixture', 'sha256': 'a' * 64}
        n = Normalizer('ethereum-mainnet')
        n.indexed_evm(row(isError='1'), 'native', source, 'fixture://native', 0)
        n.indexed_evm(row(traceId='0', type='delegatecall'), 'internal', source, 'fixture://internal', 0)
        self.assertFalse(n.transactions)
        n = Normalizer('tron-mainnet')
        nft = {'type': 'Transfer', 'token_id': '42', 'token_info': {'address': TRON, 'decimals': 0}}
        n.trc20(nft, source, 'fixture://nft', 0)
        self.assertFalse(n.transactions)

    def test_xrpl_duplicate_and_out_of_range_rejected(self):
        for rows in ([xrp_row(), xrp_row()], [{**xrp_row(), 'ledger_index': 21}]):
            c, _, _ = self.collector({'result': {'account': XRP, 'ledger_index_min': 10,
                                                   'ledger_index_max': 20, 'transactions': rows}}, name=str(len(rows)))
            with self.assertRaises(collect.DataError):
                m.xrpl(c, Namespace(command='xrpl-account', address=XRP, max_pages=1))


if __name__ == '__main__':
    unittest.main()
