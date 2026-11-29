"""Bounded, read-only mainnet collection. Standard library only; no attribution."""
import hashlib
import json
import os
import re
from urllib.parse import urlencode
from urllib.request import urlopen

import collect

EVM = {
    "ethereum": (1, "https://ethereum-rpc.publicnode.com"),
    "polygon": (137, "https://polygon.drpc.org"),
    "arbitrum": (42161, "https://arb1.arbitrum.io/rpc"),
    "optimism": (10, "https://mainnet.optimism.io"),
    "base": (8453, "https://mainnet.base.org"),
}
XRPL = "https://xrplcluster.com/"
TRON = "https://api.trongrid.io"
HEX64 = r"[0-9a-fA-F]{64}"
BASE58 = r"[1-9A-HJ-NP-Za-km-z]"


def add_commands(sub):
    for name in ("btc-address", "evm-tx", "evm-address", "tron-address", "tron-tx", "xrpl-account", "xrpl-tx"):
        p = sub.add_parser(name, help="Read-only mainnet evidence; AML risk remains UNKNOWN.")
        p.add_argument("--out", type=collect.Path, required=True, help="A new output directory.")
        p.add_argument("--txid" if name.endswith("-tx") else "--address", required=True)
        if name.startswith("evm-"):
            p.add_argument("--chain", choices=EVM, required=True)
        if name == 'evm-address':
            p.add_argument('--history', choices=('scan', 'indexer'), default='indexer', help='Indexer collects native/ERC20/internal history using ETHERSCAN_API_KEY; scan preserves the bounded RPC window.')
            p.add_argument('--page-size', type=int, default=100, help='Indexer records per page, 1..1000.')
            p.add_argument('--start-block', type=int, default=0)
            p.add_argument('--end-block', type=int, help='Inclusive indexer upper bound; otherwise freeze the current RPC height once.')
            p.add_argument('--resume', type=collect.Path, help='Prior resume.json; new output contains only newly collected pages. Keep prior evidence directories.')
            p.add_argument('--blocks', type=int, default=5, help='Scan 1..50 recent blocks for direct native transactions; not lifetime/token history.')
        if name in ("btc-address", "evm-address", "tron-address", "xrpl-account"):
            p.add_argument("--max-pages", type=int, default=3, help="Per history stream, 1..20 (default 3).")
            p.add_argument('--depth', choices=('standard', 'deep'), default='standard', help='Adaptive bounded history budget.')
            if name != 'evm-address':
                p.add_argument('--resume', type=collect.Path, help='Prior result.json cursor; retain previous evidence packets.')


def validate_args(parser, args):
    if hasattr(args, 'blocks') and not 1 <= args.blocks <= 50:
        parser.error('blocks must be between 1 and 50.')
    if hasattr(args, "max_pages") and not 1 <= args.max_pages <= 20:
        parser.error("max-pages must be between 1 and 20.")
    if args.command == 'evm-address':
        if not 1 <= args.page_size <= 1000:
            parser.error('page-size must be between 1 and 1000.')
        if args.start_block < 0 or args.end_block is not None and args.end_block < args.start_block:
            parser.error('Invalid inclusive block range.')
        if args.resume and args.history != 'indexer':
            parser.error('resume requires --history indexer.')
    if hasattr(args, "txid"):
        pattern = ("0x" if args.command.startswith("evm-") else "") + HEX64
        if not re.fullmatch(pattern, args.txid):
            parser.error("Invalid transaction hash format.")
    else:
        patterns = {"btc-address": r"(?:[13]" + BASE58 + r"{25,34}|(?:bc1|BC1)[a-zA-Z0-9]{11,87})",
                    "evm-address": r"0x[0-9a-fA-F]{40}",
                    "tron-address": "T" + BASE58 + "{33}",
                    "xrpl-account": "r" + BASE58 + "{24,34}"}
        if not re.fullmatch(patterns[args.command], args.address):
            parser.error("Invalid public address format (checksum is not verified locally).")


def require(condition, message):
    if not condition:
        raise collect.DataError(message)


def adaptive_history_bounds(mode='standard'):
    """Return conservative page/request/time budgets for address history."""
    plans = {'standard': {'max_pages': 3, 'max_requests': 60, 'max_seconds': 120},
             'deep': {'max_pages': 20, 'max_requests': 200, 'max_seconds': 300}}
    require(mode in plans, 'History mode must be standard or deep.')
    return dict(plans[mode])


class Collector:
    def __init__(self, out, *, opener=urlopen, sleep=collect.time.sleep,
                 max_requests=200, max_seconds=300, min_interval=0):
        require(type(max_requests) is int and 1 <= max_requests <= 1000, 'Invalid request budget.')
        require(isinstance(max_seconds, (int, float)) and 0 < max_seconds <= 1800, 'Invalid runtime budget.')
        require(isinstance(min_interval, (int, float)) and 0 <= min_interval <= 30, 'Invalid rate limit interval.')
        self.out, self.opener, self.sleep = out, opener, sleep
        self.sources = []
        self.max_requests, self.max_seconds = max_requests, max_seconds
        self.request_count = 0
        self.min_interval, self.started_at, self.last_request_at = min_interval, collect.time.monotonic(), None

    def _open(self, request, timeout):
        if self.request_count >= self.max_requests:
            raise collect.DataError('Request budget exhausted.')
        if collect.time.monotonic() - self.started_at >= self.max_seconds:
            raise collect.DataError('Runtime budget exhausted.')
        self.request_count += 1
        return self.opener(request, timeout=timeout)

    def get(self, url, payload=None):
        """Persist response before parsing, including bounded HTTP error bodies."""
        if self.last_request_at is not None and self.min_interval:
            wait = self.min_interval - (collect.time.monotonic() - self.last_request_at)
            if wait > 0:
                self.sleep(wait)
        self.last_request_at = collect.time.monotonic()
        index = len(self.sources) + 1
        request_body = None if payload is None else json.dumps(payload).encode()
        record = {"id": f"S{index}", "request_method": "GET" if payload is None else "POST", "request": payload}
        self.sources.append(record)

        def save_error(body, attempt):
            name = f"raw-{index:03d}-http-error-{attempt}.bin"
            (self.out / name).write_bytes(body)
            record.setdefault("http_error_artifacts", []).append({
                "artifact": name, "sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)})

        body, transport = collect.fetch(url, opener=self._open, sleep=self.sleep,
                                        data=request_body, error_sink=save_error)
        # Keep transport fields separate from the application request. The
        # normalizer needs the JSON-RPC method, not the HTTP method.
        record.update({key: value for key, value in transport.items()
                       if key not in ('id', 'request', 'request_method')})
        if 'request' in transport:
            record['transport_request'] = transport['request']
        if body is None and record.get('error') in ('Request budget exhausted.', 'Runtime budget exhausted.'):
            raise collect.DataError(record['error'])
        require(body is not None, "Source transport unavailable; see source.json.")
        name = f"raw-{index:03d}.json"
        (self.out / name).write_bytes(body)
        record["artifact"] = name
        try:
            data = json.loads(body)
            require(isinstance(data, (dict, list)), "Expected JSON object or array.")
            return data
        except (ValueError, UnicodeError) as exc:
            record.update(status="unavailable", transport_status="ok", error="Invalid JSON response.")
            raise collect.DataError("Invalid JSON response.") from exc

    def rpc(self, url, method, params, *, evm=False):
        payload = {"method": method, "params": params}
        if evm:
            payload.update(jsonrpc="2.0", id=1)
        data = self.get(url, payload)
        require(isinstance(data, dict) and "error" not in data and "result" in data,
                "RPC returned an error or invalid envelope.")
        if evm:
            require(data.get("id") == 1 and data.get("jsonrpc") == "2.0", "Invalid JSON-RPC identity.")
        result = data["result"]
        require(result is not None, "RPC result is null: unavailable, pending or not found.")
        require(not isinstance(result, dict) or ("error" not in result and result.get("status") != "error"),
                "RPC application error; not an empty history.")
        return result


ETHERSCAN = "https://api.etherscan.io/v2/api"
HISTORY_ACTIONS = {"native": "txlist", "erc20": "tokentx", "internal": "txlistinternal"}


def indexer_page(c, params, api_key):
    """Retry HTTP-200 quota errors too; preserve each attempt as separate evidence."""
    for attempt in range(3):
        # Historical endpoint plans have varied. Conservative pacing is intentional.
        c.sleep(0.6)
        data = c.get(ETHERSCAN + "?" + urlencode({**params, "apikey": api_key}))
        source = c.sources[-1]
        source['indexer'] = {k: v for k, v in params.items()}
        if isinstance(data, dict):
            if data.get('status') == '1' and isinstance(data.get('result'), list):
                return data['result']
            if (data.get('status') == '0' and data.get('message') == 'No transactions found'
                    and data.get('result') == []):
                return []
        source.update(status='unavailable', transport_status='ok', error='Indexer application error or invalid envelope.')
        text = str(data.get('result', '')).lower() if isinstance(data, dict) else ''
        if not any(word in text for word in ('rate limit', 'max rate', 'too many requests')) or attempt == 2:
            raise collect.DataError('Indexer unavailable: authorization, quota, unsupported chain or invalid response; see source log.')
        c.sleep(2 ** attempt)
    raise collect.DataError('Indexer retry budget exhausted.')


def history_row(row, stream, address, start, end):
    """Validate identity/scope without asserting indexer claims are receipt proofs."""
    require(isinstance(row, dict), 'Invalid indexer history row.')
    require(isinstance(row.get('hash'), str) and re.fullmatch('0x' + HEX64, row['hash']),
            'Invalid indexer transaction hash.')
    for key in ('blockNumber', 'timeStamp', 'value'):
        require(isinstance(row.get(key), str) and re.fullmatch(r'[0-9]{1,80}', row[key]),
                'Invalid indexer integer: ' + key)
    require(start <= int(row['blockNumber']) <= end, 'Indexer row outside frozen block range.')
    for key in ('from', 'to', 'contractAddress'):
        value = row.get(key, '')
        require(isinstance(value, str) and (value == '' or re.fullmatch(r'0x[0-9a-fA-F]{40}', value)),
                'Invalid indexer address.')
    require(address.lower() in (row.get('from', '').lower(), row.get('to', '').lower(),
                               row.get('contractAddress', '').lower() if stream != 'erc20' else ''),
            'Indexer row does not involve the requested address.')
    if stream == 'internal':
        require(isinstance(row.get('traceId'), str) and re.fullmatch(r'[0-9_]{1,128}', row['traceId']),
                'Invalid indexer trace identity.')
    if stream == 'erc20':
        require(bool(row.get('contractAddress')), 'Indexer token contract missing.')


def evm_history(c, chain, address, pages=3, *, page_size=100, start_block=0,
                end_block=None, resume=None, api_key=None, max_seconds=120):
    """Bounded source history. Resume cursors never imply lifetime completeness.

    Resume outputs are deltas, not copies of old evidence. No per-row RPC calls.
    """
    require(chain in EVM and type(pages) is int and 1 <= pages <= 20 and
            type(page_size) is int and 1 <= page_size <= 1000, 'Invalid history bounds.')
    require(type(start_block) is int and start_block >= 0 and
            (end_block is None or type(end_block) is int and end_block >= start_block), 'Invalid history range.')
    require(isinstance(address, str) and re.fullmatch(r'0x[0-9a-fA-F]{40}', address), 'Invalid history address.')
    require(isinstance(max_seconds, (int, float)) and 0 < max_seconds <= 600, 'Invalid runtime budget.')
    deadline = collect.time.monotonic() + max_seconds
    scope = {'provider': 'etherscan-v2', 'chain_id': EVM[chain][0], 'address': address.lower(),
             'start_block': start_block, 'page_size': page_size}
    state = None
    if resume is not None:
        try:
            path = collect.Path(resume)
            require(path.stat().st_size <= 1024 * 1024, 'Resume state exceeds size bound.')
            state = json.loads(path.read_text())
            require(isinstance(state, dict) and state.get('version') == 1 and state.get('scope') == scope,
                    'Resume state scope mismatch.')
            require(type(state.get('end_block')) is int and state['end_block'] >= start_block and
                    (end_block is None or state['end_block'] == end_block), 'Resume block range mismatch.')
            require(isinstance(state.get('streams'), dict) and set(state['streams']) == set(HISTORY_ACTIONS),
                    'Invalid resume streams.')
            for stream in state['streams'].values():
                require(isinstance(stream, dict) and type(stream.get('next_page')) is int and
                        1 <= stream['next_page'] <= 10001 and type(stream.get('exhausted')) is bool and
                        isinstance(stream.get('page_hashes'), list) and
                        len(stream['page_hashes']) == stream['next_page'] - 1 and
                        all(isinstance(h, str) and re.fullmatch(HEX64, h) for h in stream['page_hashes']),
                        'Invalid resume cursor.')
            end_block = state['end_block']
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise collect.DataError('Invalid resume state: ' + str(exc)) from exc
    key = api_key if api_key is not None else os.environ.get('ETHERSCAN_API_KEY', '')
    require(bool(key), 'Indexer unavailable: set ETHERSCAN_API_KEY. No RPC history fallback was attempted.')
    if end_block is None:
        chain_id, url = EVM[chain]
        require(quantity(c.rpc(url, 'eth_chainId', [], evm=True)) == chain_id, 'RPC chain ID mismatch.')
        end_block = quantity(c.rpc(url, 'eth_blockNumber', [], evm=True))
        require(end_block >= start_block, 'Start block is above current height.')
    if state is None:
        state = {'version': 1, 'scope': scope, 'end_block': end_block,
                 'streams': {name: {'next_page': 1, 'exhausted': False, 'page_hashes': []}
                             for name in HISTORY_ACTIONS}}

    def checkpoint():
        path = c.out / 'resume.json'
        temp = c.out / 'resume.json.tmp'
        temp.write_text(json.dumps(state, indent=2) + '\n')
        temp.replace(path)

    checkpoint()
    streams = {}
    for name, action in HISTORY_ACTIONS.items():
        cursor = state['streams'][name]
        rows, error, successful_pages = [], None, 0
        for _ in range(pages):
            if collect.time.monotonic() >= deadline:
                error = 'Runtime budget exhausted; resume from saved cursor.'
                break
            if cursor['exhausted'] or cursor['next_page'] * page_size > 10000:
                break
            params = {'chainid': EVM[chain][0], 'module': 'account', 'action': action,
                      'address': address.lower(), 'startblock': start_block, 'endblock': end_block,
                      'sort': 'asc', 'page': cursor['next_page'], 'offset': page_size}
            try:
                page = indexer_page(c, params, key)
                require(len(page) <= page_size, 'Oversize indexer page.')
                for row in page:
                    history_row(row, name, address, start_block, end_block)
                digest = hashlib.sha256(json.dumps(page, sort_keys=True).encode()).hexdigest()
                require(not page or digest not in cursor['page_hashes'], 'Repeated indexer page; cursor not advanced.')
            except collect.DataError as exc:
                error = str(exc)
                if c.sources and c.sources[-1]['status'] == 'ok':
                    c.sources[-1].update(status='unavailable', transport_status='ok', error=error)
                break
            rows.extend(page)
            successful_pages += 1
            cursor['next_page'] += 1
            cursor['page_hashes'].append(digest)
            cursor['exhausted'] = len(page) < page_size
            checkpoint()
        status = ('exhausted_for_source' if cursor['exhausted'] else
                  'unavailable' if error and not successful_pages else 'partial')
        streams[name] = {'records': rows, 'history_status': status, 'next_page': cursor['next_page'],
                         'successful_pages': successful_pages, 'error': error,
                         'limit_reason': 'provider_window_cap' if not cursor['exhausted'] and cursor['next_page'] * page_size > 10000 else
                                         'source_error' if error else 'page_budget' if not cursor['exhausted'] else None}
    exhausted = all(v['history_status'] == 'exhausted_for_source' for v in streams.values())
    return {'streams': streams, 'chain_id': EVM[chain][0], 'block_range': [start_block, end_block],
            'history_status': 'exhausted_for_source' if exhausted else 'partial',
            'collection_status': 'unavailable' if all(v['history_status'] == 'unavailable' for v in streams.values()) else 'ok',
            'resume_state': 'resume.json', 'is_resume_delta': resume is not None,
            'coverage': 'Etherscan V2 indexed native transactions, ERC20 events and internal traces in an inclusive frozen block range. At most 10000 records per stream/range; larger histories require narrower independent ranges. Source exhaustion is not lifetime completeness, finality, receipt verification, sanctions clearance or Source of Funds. Keep all prior evidence directories when resuming; this output contains only new pages. No RPC address scan fallback.'}


def quantity(value):
    require(isinstance(value, str) and re.fullmatch(r"0x(?:0|[1-9a-fA-F][0-9a-fA-F]*)", value),
            "Invalid RPC hex quantity.")
    return int(value, 16)


def btc_address(c, address, pages, *, cursor=None):
    require(type(pages) is int and 1 <= pages <= 20, 'Invalid BTC history page budget.')
    require(cursor is None or isinstance(cursor, str) and re.fullmatch(HEX64, cursor), 'Invalid BTC cursor.')
    base = "https://blockstream.info/api/address/" + address
    stats = c.get(base)
    require(isinstance(stats, dict) and stats.get("address") == address and
            all(isinstance(stats.get(k), dict) and type(stats[k].get("tx_count")) is int
                for k in ("chain_stats", "mempool_stats")), "Invalid Esplora address summary.")
    rows, seen = [], set()
    for _ in range(pages):
        page = c.get(base + "/txs/chain" + ("/" + cursor if cursor else ""))
        require(isinstance(page, list) and len(page) <= 25, "Invalid Esplora page.")
        for tx in page:
            require(isinstance(tx, dict) and isinstance(tx.get("txid"), str) and
                    re.fullmatch(HEX64, tx["txid"]), "Invalid Esplora transaction identity.")
            require(tx["txid"] not in seen, "Repeated Esplora pagination transaction.")
            item = collect.btc_transaction(json.dumps(tx).encode(), tx["txid"])
            require(item["status"]["confirmed"] is True, "Unconfirmed transaction in confirmed history.")
            seen.add(tx["txid"])
            rows.append(item)
        cursor = page[-1]["txid"] if len(page) == 25 else None
        if cursor is None:
            break
    return {"summary": stats, "transactions": rows, "next_cursor": cursor,
            "history_status": "partial" if cursor else "exhausted_for_source",
            "coverage": "Confirmed Esplora history only. Mempool counts in summary, not mempool history. Not a stable snapshot; no clustering or SoF."}


def evm_tx(c, chain, txid):
    chain_id, url = EVM[chain]
    require(quantity(c.rpc(url, "eth_chainId", [], evm=True)) == chain_id, "RPC chain ID mismatch.")
    tx = c.rpc(url, "eth_getTransactionByHash", [txid], evm=True)
    require(isinstance(tx, dict) and str(tx.get("hash")).lower() == txid.lower(), "RPC transaction hash mismatch.")
    receipt = c.rpc(url, "eth_getTransactionReceipt", [txid], evm=True)
    require(isinstance(receipt, dict) and str(receipt.get("transactionHash")).lower() == txid.lower(),
            "RPC receipt transaction hash mismatch.")
    require(tx.get("blockHash") is not None and tx.get("blockHash") == receipt.get("blockHash") and
            tx.get("blockNumber") is not None and tx.get("blockNumber") == receipt.get("blockNumber"),
            "Transaction and receipt block mismatch or pending transaction.")
    status = quantity(receipt.get("status"))
    require(status in (0, 1) and isinstance(receipt.get("logs"), list), "Invalid receipt status/logs.")
    value = str(quantity(tx.get("value")))
    return {"txid": txid, "chain_id": chain_id, "transaction": tx, "receipt": receipt,
            "execution_status": "success" if status else "failed", "value_raw": value, "decimals": 18,
            "coverage": "One transaction and receipt. Value is requested native value, not proof of receipt on failure. Raw logs retained, not decoded token transfers. No traces, internal transfers, address history or finality proof."}


def evm_address(c, chain, address, blocks, *, token_events=False):
    """Bounded direct-transaction scan; no negative lifetime-risk inference."""
    chain_id, url = EVM[chain]
    require(quantity(c.rpc(url, 'eth_chainId', [], evm=True)) == chain_id, 'RPC chain ID mismatch.')
    end = quantity(c.rpc(url, 'eth_blockNumber', [], evm=True))
    rows = []
    for height in range(max(0, end - blocks + 1), end + 1):
        block = c.rpc(url, 'eth_getBlockByNumber', [hex(height), True], evm=True)
        require(isinstance(block, dict) and quantity(block.get('number')) == height and isinstance(block.get('transactions'), list), 'Invalid block scan response.')
        timestamp = quantity(block.get('timestamp'))
        for tx in block['transactions']:
            require(isinstance(tx, dict), 'Block scan requires full transaction objects.')
            if address.lower() not in (str(tx.get('from')).lower(), str(tx.get('to')).lower()):
                continue
            receipt = c.rpc(url, 'eth_getTransactionReceipt', [tx['hash']], evm=True)
            require(isinstance(receipt, dict) and receipt.get('transactionHash') == tx['hash'] and receipt.get('blockHash') == block.get('hash'), 'Scanned receipt mismatch.')
            status = quantity(receipt.get('status'))
            require(status in (0, 1), 'Invalid scanned execution status.')
            rows.append({'txid': tx['hash'], 'from': tx.get('from'), 'to': tx.get('to'),
                         'amount_raw': str(quantity(tx.get('value'))), 'decimals': 18,
                         'timestamp': timestamp, 'execution_status': 'success' if status else 'failed',
                         'transaction': tx, 'receipt': receipt})
    if token_events:
        topic = '0x' + 'ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
        account_topic = '0x' + '0' * 24 + address[2:].lower()
        known = {row['txid'].lower() for row in rows}
        hashes = set()
        for topics in ([topic, account_topic], [topic, None, account_topic]):
            try:
                logs = c.rpc(url, 'eth_getLogs', [{'fromBlock':hex(max(0,end-blocks+1)), 'toBlock':hex(end), 'topics':topics}], evm=True)
                require(isinstance(logs, list), 'Invalid token event search response.')
                for log in logs:
                    require(isinstance(log, dict) and isinstance(log.get('transactionHash'), str), 'Invalid token search log.')
                    hashes.add(log['transactionHash'])
            except collect.DataError:
                c.sources[-1]['status'] = 'unavailable'
        for txid in sorted(hashes)[:50]:
            if txid.lower() in known:
                continue
            tx = c.rpc(url, 'eth_getTransactionByHash', [txid], evm=True)
            receipt = c.rpc(url, 'eth_getTransactionReceipt', [txid], evm=True)
            require(isinstance(tx, dict) and isinstance(receipt, dict) and tx.get('hash') == txid and receipt.get('transactionHash') == txid and tx.get('blockHash') == receipt.get('blockHash'), 'Token search transaction/receipt mismatch.')
            rows.append({'txid':txid,'transaction':tx,'receipt':receipt,'execution_status':'success' if quantity(receipt['status']) == 1 else 'failed'})
        for row in rows[:50]:
            enrich_evm(c, chain, row['transaction'], row['receipt'])
    return {'transactions': rows, 'chain_id': chain_id, 'block_range': [max(0, end-blocks+1), end],
            'history_status': 'partial', 'coverage': 'Recent bounded blocks only. Direct native transactions and bounded Transfer event search when enabled (max 50 discovered transaction hashes; metadata enrichment max 50 transactions/20 contracts each). Failed requested values are not receipts. No internal transfers, lifetime history, sanctions or SoF. A failed event query remains unavailable in source log; no match is not LOW.'}


def tron_page(c, url):
    data = c.get(url)
    require(isinstance(data, dict) and data.get("success") is True and isinstance(data.get("data"), list)
            and isinstance(data.get("meta"), dict), "TronGrid application error or invalid page.")
    return data


def tron_address(c, address, pages, *, cursors=None, upper_timestamp=None):
    require(type(pages) is int and 1 <= pages <= 20, 'Invalid TRON history page budget.')
    cursors = cursors or {}
    require(isinstance(cursors, dict) and set(cursors) <= {'transactions', 'trc20'} and
            all(v is None or isinstance(v, str) and 0 < len(v) <= 4096 for v in cursors.values()), 'Invalid TRON cursor.')
    streams = {}
    upper_timestamp = int(collect.time.time() * 1000) if upper_timestamp is None else upper_timestamp
    require(type(upper_timestamp) is int and upper_timestamp>=0,'Invalid TRON resume timestamp.')
    for name, suffix in (("transactions", ""), ("trc20", "/trc20")):
        rows, cursor, seen = [], cursors.get(name), set()
        # Freeze the upper time bound across all pages in this stream.
        params = {"only_confirmed": "true", "limit": 200, "order_by": "block_timestamp,desc",
                  "max_timestamp": upper_timestamp}
        for _ in range(pages):
            if cursor:
                params["fingerprint"] = cursor
            page = tron_page(c, TRON + "/v1/accounts/" + address + "/transactions" + suffix + "?" + urlencode(params))
            require(len(page["data"]) <= 200, "Oversize TronGrid page.")
            for row in page["data"]:
                require(isinstance(row, dict), "Invalid TronGrid row.")
                key = "transaction_id" if name == "trc20" else "txID"
                require(isinstance(row.get(key), str) and re.fullmatch(HEX64, row[key]), "Invalid TRON transaction identity.")
                if name == "trc20":
                    require(all(k in row for k in ("from", "to", "type", "token_info")), "Invalid TRC20 event.")
                    # Preserve transfer vs approval/NFT semantics and untrusted token metadata verbatim.
                rows.append(row)
            cursor = page["meta"].get("fingerprint")
            require(cursor is None or isinstance(cursor, str) and 0 < len(cursor) <= 4096,
                    "Invalid TronGrid fingerprint.")
            if not cursor:
                break
            require(cursor not in seen, "Repeated TronGrid fingerprint.")
            seen.add(cursor)
        streams[name] = {"records": rows, "next_cursor": cursor, "query": params,
                         "history_status": "partial" if cursor else "exhausted_for_source"}
    return {"streams": streams, "coverage": "Confirmed TronGrid indexed transactions and TRC20 endpoint records. Not internal transaction history. TRC20 endpoint may include approvals and TRC721; raw type/value/token_info are not a verified fungible receipt or trusted token identity."}


def tron_tx(c, txid):
    tx = c.get(TRON + "/walletsolidity/gettransactionbyid", {"value": txid})
    require(isinstance(tx, dict) and str(tx.get("txID")).lower() == txid.lower() and
            isinstance(tx.get("raw_data"), dict), "TRON transaction unavailable or identity mismatch.")
    info = c.get(TRON + "/wallet/gettransactioninfobyid", {"value": txid})
    require(isinstance(info, dict) and str(info.get("id")).lower() == txid.lower() and
            type(info.get("blockNumber")) is int, "TRON execution info unavailable or identity mismatch.")
    return {"transaction": tx, "execution_info": info,
            "coverage": "Solidified transaction body and execution info, including raw logs when supplied. No ABI decoding, attribution or assertion that every contract call is a transfer."}


def xrpl_row(row):
    require(isinstance(row, dict), "Invalid XRPL transaction entry.")
    tx = row.get("tx_json")
    meta = row.get("meta")
    require(isinstance(tx, dict) and isinstance(tx.get("TransactionType"), str) and
            isinstance(meta, dict) and isinstance(meta.get("TransactionResult"), str) and
            type(row.get("validated")) is bool, "Invalid XRPL transaction/metadata.")
    txid = row.get("hash", tx.get("hash"))
    require(isinstance(txid, str) and re.fullmatch(HEX64, txid), "Invalid XRPL transaction hash.")
    delivered = None
    if row["validated"] and tx["TransactionType"] == "Payment" and meta["TransactionResult"] == "tesSUCCESS":
        amount = meta.get("delivered_amount")
        if isinstance(amount, str) and re.fullmatch(r"[0-9]+", amount):
            delivered = {"asset": "XRP", "amount_raw": amount, "decimals": 6}
        elif isinstance(amount, dict):
            from review import delivered_xrp_amount
            delivered = delivered_xrp_amount(row)
    return {"txid": txid, "validated": row["validated"], "transaction": tx, "meta": meta,
            "source_tag": tx.get("SourceTag"), "destination_tag": tx.get("DestinationTag"),
            "delivered_amount": delivered, "ledger_index": row.get("ledger_index", tx.get("ledger_index"))}


def xrpl(c, args, *, cursor=None, pinned_range=None):
    coverage = "XRPL API v2. Tags are routing identifiers, not separate accounts. Only validated successful Payment metadata delivered_amount is a receipt; never Amount/DeliverMax fallback. History limited to server ledger range."
    if args.command == "xrpl-tx":
        result = c.rpc(XRPL, "tx", [{"transaction": args.txid.upper(), "binary": False, "api_version": 2}])
        row = xrpl_row(result)
        require(row["txid"].upper() == args.txid.upper(), "XRPL transaction hash mismatch.")
        return {"transaction": row, "coverage": coverage}
    params = {"account": args.address, "ledger_index_min": -1, "ledger_index_max": -1,
              "binary": False, "forward": False, "limit": 200, "api_version": 2}
    require(cursor is None or isinstance(cursor, (str, dict)), 'Invalid XRPL cursor.')
    if pinned_range is not None:
        require(isinstance(pinned_range,list) and len(pinned_range)==2 and all(type(v) is int and v>=0 for v in pinned_range) and pinned_range[0]<=pinned_range[1], 'Invalid XRPL resume ledger range.')
        params.update(ledger_index_min=pinned_range[0],ledger_index_max=pinned_range[1])
    rows, marker, seen = [], cursor, set()
    seen_transactions = set()
    ledger_range = pinned_range
    for _ in range(args.max_pages):
        if marker is not None:
            params["marker"] = marker
        page = c.rpc(XRPL, "account_tx", [params.copy()])
        require(isinstance(page, dict) and page.get("account") == args.address and
                isinstance(page.get("transactions"), list) and
                all(type(page.get(k)) is int and page[k] >= 0 for k in ("ledger_index_min", "ledger_index_max")),
                "Invalid XRPL account_tx response.")
        current_range = [page["ledger_index_min"], page["ledger_index_max"]]
        require(current_range[0] <= current_range[1], "Invalid XRPL ledger range.")
        if ledger_range is None:
            ledger_range = current_range
            params.update(ledger_index_min=ledger_range[0], ledger_index_max=ledger_range[1])
        require(current_range == ledger_range, "XRPL pagination ledger range changed.")
        for raw in page["transactions"]:
            row = xrpl_row(raw)
            require(row['validated'] is True, 'Unvalidated XRPL account history row.')
            require(row['txid'].upper() not in seen_transactions, 'Repeated XRPL history transaction.')
            require(type(row['ledger_index']) is int and ledger_range[0] <= row['ledger_index'] <= ledger_range[1],
                    'XRPL transaction outside pinned ledger range.')
            seen_transactions.add(row['txid'].upper())
            rows.append(row)
        marker = page.get("marker")
        if marker is None:
            break
        key = json.dumps(marker, sort_keys=True)
        require(key not in seen, "Repeated XRPL marker.")
        seen.add(key)
    return {"transactions": rows, "ledger_range": ledger_range, "next_marker": marker,
            "history_status": "partial" if marker is not None else "exhausted_for_source", "coverage": coverage}


def enrich_evm(c, chain, tx, receipt):
    url = EVM[chain][1]
    if tx.get('blockTimestamp') is None:
        try:
            c.rpc(url, 'eth_getBlockByHash', [tx['blockHash'], False], evm=True)
        except collect.DataError:
            c.sources[-1]['status'] = 'unavailable'
    contracts = {log.get('address', '').lower() for log in receipt.get('logs', [])
                 if len(log.get('topics', [])) == 3 and log['topics'][0].lower() == '0x' + 'ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'}
    for contract in sorted(contracts)[:20]:
        try:
            c.rpc(url, 'eth_call', [{'to': contract, 'data': '0x313ce567'}, tx['blockNumber']], evm=True)
        except collect.DataError:
            c.sources[-1]['status'] = 'unavailable'


def run(args, *, opener=urlopen, sleep=collect.time.sleep):
    args.out.mkdir(parents=True, exist_ok=False)
    plan = adaptive_history_bounds(getattr(args, 'depth', 'standard'))
    c = Collector(args.out, opener=opener, sleep=sleep,
                  max_requests=plan['max_requests'], max_seconds=plan['max_seconds'])
    if hasattr(args, 'max_pages'):
        args.max_pages = min(args.max_pages, plan['max_pages'])
    result = {"aml_risk": "UNKNOWN", "status": "unavailable", "command": args.command}
    result.update({k: getattr(args, k) for k in ("address", "txid", "chain") if hasattr(args, k)})
    try:
        previous = None
        if args.command != 'evm-address' and getattr(args, 'resume', None):
            previous = json.loads(collect.Path(args.resume).read_text())
            require(previous.get('command') == args.command and previous.get('address') == getattr(args, 'address', None), 'Resume query mismatch.')
        if args.command == "btc-address":
            data = btc_address(c, args.address, args.max_pages, cursor=previous.get('next_cursor') if previous else None)
        elif args.command == "evm-tx":
            data = evm_tx(c, args.chain, args.txid)
        elif args.command == "evm-address":
            if getattr(args, 'history', 'scan') == 'indexer':
                data = evm_history(c, args.chain, args.address, getattr(args, 'max_pages', 3),
                                   page_size=getattr(args, 'page_size', 100), start_block=getattr(args, 'start_block', 0),
                                   end_block=getattr(args, 'end_block', None), resume=getattr(args, 'resume', None))
            elif not getattr(args, 'blocks', None):
                raise collect.DataError("Address history unavailable: standard Ethereum JSON-RPC has no address-history method. Specify a bounded block scan.")
            else:
                data = evm_address(c, args.chain, args.address, args.blocks, token_events=True)
        elif args.command == "tron-address":
            data = tron_address(c, args.address, args.max_pages, cursors={name:stream.get('next_cursor') for name,stream in previous.get('streams',{}).items()} if previous else getattr(args, 'cursors', None), upper_timestamp=next(iter(previous.get('streams',{}).values()),{}).get('query',{}).get('max_timestamp') if previous else None)
        elif args.command == "tron-tx":
            data = tron_tx(c, args.txid)
        else:
            data = xrpl(c, args, cursor=previous.get('next_marker') if previous else getattr(args, 'cursor', None), pinned_range=previous.get('ledger_range') if previous else None)
        result.update(data, status=data.get("collection_status", "ok"))
        if args.command == 'evm-tx':
            # Optional context failures must not invalidate the transaction receipt.
            tx = data['transaction']
            enrich_evm(c, args.chain, tx, data['receipt'])
    except collect.DataError as exc:
        result["error"] = str(exc)
        if c.sources and c.sources[-1]["status"] == "ok":
            c.sources[-1].update(status="unavailable", transport_status="ok", error=str(exc))
    # Stable observation envelopes retain provenance even when provider payloads
    # have different chain-specific structures. Raw artifacts remain authoritative.
    result['observations'] = [
        {'id': 'O' + str(i), 'source_id': source['id'],
         'observed_at': source['retrieved_at'], 'artifact': source.get('artifact'),
         'sha256': source.get('sha256'), 'status': source['status']}
        for i, source in enumerate(c.sources, 1)]
    (args.out / "source.json").write_text(json.dumps({"status": result["status"], "sources": c.sources}, ensure_ascii=False, indent=2) + "\n")
    (args.out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": result["status"], "out": str(args.out), "aml_risk": "UNKNOWN"}))
    return 0 if result["status"] == "ok" else 2
