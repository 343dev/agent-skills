"""Normalize saved read-only responses, with exact per-observation provenance.

No allocation between BTC inputs/outputs, ownership inference, or risk scoring.
"""
import hashlib
import json
import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlsplit

TRANSFER = 'ddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'
EXPLORERS = {'ethereum': 'https://etherscan.io/tx/', 'polygon': 'https://polygonscan.com/tx/',
             'base': 'https://basescan.org/tx/', 'optimism': 'https://optimistic.etherscan.io/tx/',
             'arbitrum': 'https://arbiscan.io/tx/'}
B58 = '123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz'


def tron_address(value):
    """Public hex-to-Base58Check encoding; never handles private key material."""
    if not isinstance(value, str):
        raise ValueError('TRON address missing.')
    if re.fullmatch(r'T[1-9A-HJ-NP-Za-km-z]{33}', value):
        n = 0
        for char in value:
            n = n * 58 + B58.index(char)
        raw = n.to_bytes(25, 'big')
        if raw[0] != 0x41 or hashlib.sha256(hashlib.sha256(raw[:-4]).digest()).digest()[:4] != raw[-4:]:
            raise ValueError('Invalid TRON address checksum.')
        return value
    value = value.removeprefix('0x')
    if len(value) == 40:
        value = '41' + value
    if not re.fullmatch(r'41[0-9a-fA-F]{40}', value):
        raise ValueError('Invalid TRON hex address.')
    raw = bytes.fromhex(value)
    checksum = hashlib.sha256(hashlib.sha256(raw).digest()).digest()[:4]
    n, result = int.from_bytes(raw + checksum, 'big'), ''
    while n:
        n, remainder = divmod(n, 58)
        result = B58[remainder] + result
    return result


def iso(seconds):
    if type(seconds) not in (int, float) or seconds < 0:
        raise ValueError('A blockchain timestamp is missing or invalid.')
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def hexint(value):
    if not isinstance(value, str) or not re.fullmatch(r'0x[0-9a-fA-F]+', value):
        raise ValueError('Invalid hexadecimal quantity.')
    return int(value, 16)


def decimal_units(value):
    """Represent issued-currency delivered value exactly, without float/rounding."""
    if not isinstance(value, str) or len(value) > 128:
        raise ValueError('Invalid issued-currency value.')
    number = Decimal(value)
    if not number.is_finite() or number < 0:
        raise ValueError('Issued-currency value must be nonnegative and finite.')
    sign, digits, exponent = number.as_tuple()
    if abs(exponent) > 36:
        raise ValueError('Issued-currency precision exceeds report bounds.')
    coefficient = int(''.join(map(str, digits)))
    return str(coefficient * 10 ** max(0, exponent)), max(0, -exponent)


def load_sources(directory):
    """Verify artifacts before interpreting them; never follow paths out of case."""
    directory = Path(directory).resolve()
    log = json.loads((directory / 'source.json').read_text())
    records = log.get('sources', [log])
    sources, payloads, evidence = [], [], []
    for i, record in enumerate(records, 1):
        source = {k: record[k] for k in ('url', 'retrieved_at', 'status', 'sha256', 'bytes', 'artifact', 'error', 'indexer', 'origin', 'recorded_from') if k in record}
        source['id'] = f'S{i}'
        source.setdefault('origin', 'TEST_FIXTURE')
        source['coverage'] = 'Saved API response; completeness of history and attribution are not assumed.'
        sources.append(source)
        if source.get('status') not in ('ok', 'partial') or not source.get('artifact'):
            continue
        artifact = directory / source['artifact']
        if artifact.is_symlink() or artifact.resolve().parent != directory:
            raise ValueError('Evidence artifact must be a regular file inside the collection directory.')
        body = artifact.read_bytes()
        if len(body) > 64 * 1024 * 1024 or hashlib.sha256(body).hexdigest() != source.get('sha256'):
            raise ValueError('Evidence artifact hash/size verification failed: ' + source['id'])
        if 'bytes' in source and len(body) != source['bytes']:
            raise ValueError('Evidence artifact byte count mismatch.')
        evidence.append({'id': f'E{i}', 'source_id': source['id'], 'kind': 'onchain',
                         'observed_at': source['retrieved_at'], 'observation': 'Source response received and verified against SHA-256.',
                         'locator': artifact.as_uri(), 'artifact_sha256': source['sha256']})
        if artifact.suffix == '.xml':
            continue
        payload = json.loads(body)
        payloads.append((source, record.get('request') or {}, payload, artifact.as_uri()))
    return sources, evidence, payloads


class Normalizer:
    def __init__(self, chain):
        self.chain = chain
        self.nodes = {}
        self.transactions = {}
        self.flows = []
        self.evidence = []
        self.notes = []
        self.asset_decimals = {}

    def note(self, message):
        if message not in self.notes:
            self.notes.append(message)

    def transfer(self, txid, locator, sender, recipient, raw, decimals, time, source, uri,
                 *, asset, symbol=None, source_ids=(), **extra):
        if not all(isinstance(v, str) and v for v in (txid, sender, recipient, asset)):
            raise ValueError('Transfer identifiers missing.')
        raw = str(raw)
        if not re.fullmatch(r'[0-9]+', raw) or len(raw) > 160:
            raise ValueError('Transfer amount is not a bounded nonnegative integer.')
        if decimals is not None and (type(decimals) is not int or not 0 <= decimals <= 36):
            raise ValueError('Transfer decimals outside supported range.')
        if decimals is not None and asset.startswith('trc20:'):
            if asset in self.asset_decimals and self.asset_decimals[asset] != decimals:
                raise ValueError('Conflicting provider decimals for canonical token contract.')
            self.asset_decimals[asset] = decimals
        ident = self.chain + ':' + txid + ':' + locator
        if ident in self.transactions:
            existing = self.transactions[ident]
            if any(existing[k] != v for k, v in [('from', sender), ('to', recipient), ('asset', asset), ('amount_raw', raw), ('decimals', decimals), ('time', time)]):
                raise ValueError('Conflicting duplicate event: ' + ident)
            self.note('A repeated observation of the same event was deduplicated; original responses are retained in the source log.')
            return
        eid = 'N' + str(len(self.evidence) + 1)
        self.evidence.append({'id': eid, 'source_id': source['id'], 'kind': 'onchain',
                              'observed_at': source['retrieved_at'], 'locator': uri + '#' + locator,
                              'artifact_sha256': source['sha256'], 'observation': f'{txid}, {locator}: {sender} → {recipient}; {raw} raw units of {asset}.',
                              'supporting_source_ids': list(source_ids)})
        for address in (sender, recipient):
            self.nodes.setdefault(address, {'id': address, 'label': address, 'kind': 'address'})
        explorer = ('https://blockstream.info/tx/' if self.chain == 'bitcoin-mainnet' else
                    'https://tronscan.org/#/transaction/' if self.chain == 'tron-mainnet' else
                    'https://livenet.xrpl.org/transactions/' if self.chain == 'xrpl-mainnet' else
                    EXPLORERS.get(self.chain.removesuffix('-mainnet'), ''))
        extra['supporting_source_ids'] = list(source_ids)
        tx = {'id': ident, 'txid': txid, 'event_locator': locator, 'chain': self.chain, 'from': sender, 'to': recipient,
              'asset': asset, 'amount_raw': raw, 'decimals': decimals, 'time': time, 'source_id': source['id'],
              'evidence_ids': [eid], 'confirmed': True, 'explorer_url': explorer + txid, **extra}
        if symbol:
            tx['symbol'] = symbol
        self.transactions[ident] = tx
        self.flows.append({**tx, 'id': 'flow:' + ident, 'transaction_id': ident, 'relation': 'onchain', 'fund_continuity': 'unknown'})

    def btc(self, tx, source, uri):
        if not isinstance(tx, dict) or tx.get('status', {}).get('confirmed') is not True:
            self.note('Unconfirmed BTC transactions are not shown as executed transfers.')
            return
        time = iso(tx['status'].get('block_time'))
        txid = tx['txid']
        txnode = 'bitcoin-tx:' + txid
        self.nodes[txnode] = {'id': txnode, 'label': 'Transaction ' + txid[:10] + '…', 'kind': 'transaction'}
        for i, vin in enumerate(tx.get('vin', [])):
            prev = vin.get('prevout')
            if not prev or not prev.get('scriptpubkey_address'):
                continue
            self.transfer(txid, f'vin/{i}', prev['scriptpubkey_address'], txnode, prev['value'], 8, time, source, uri,
                          asset='native:BTC', symbol='BTC', edge_semantics='utxo_input', previous_outpoint=f"{vin['txid']}:{vin['vout']}")
        for i, output in enumerate(tx.get('vout', [])):
            address = output.get('scriptpubkey_address')
            if not address:
                self.note('BTC outputs without an address representation remain in raw evidence and are not attributed to an owner.')
                continue
            self.transfer(txid, f'vout/{i}', txnode, address, output['value'], 8, time, source, uri,
                          asset='native:BTC', symbol='BTC', edge_semantics='utxo_output')
        self.note('BTC is shown through transaction nodes: allocation of specific inputs to outputs, change, and common ownership are not assumed. Do not add both sides of one transaction.')

    def evm(self, tx, receipt, time, source, uri, metadata):
        if hexint(receipt.get('status')) != 1:
            self.note('Failed EVM transactions are retained in evidence but are not shown as received funds.')
            return
        if tx.get('hash', '').lower() != receipt.get('transactionHash', '').lower() or tx.get('blockHash') != receipt.get('blockHash'):
            raise ValueError('EVM transaction/receipt identity mismatch.')
        txid = tx['hash']
        recipient = tx.get('to') or receipt.get('contractAddress')
        value = hexint(tx['value'])
        if value and recipient:
            self.transfer(txid, 'native', tx['from'].lower(), recipient.lower(), value, 18, time, source, uri,
                          asset='native:POL' if self.chain == 'polygon-mainnet' else 'native:ETH', symbol='POL' if self.chain == 'polygon-mainnet' else 'ETH', edge_semantics='native_transfer')
        for i, log in enumerate(receipt.get('logs', [])):
            topics = log.get('topics', [])
            if not topics or topics[0].removeprefix('0x').lower() != TRANSFER or log.get('removed') is True:
                continue
            # ERC721 has four topics; ERC20 Transfer has exactly three and one uint256.
            if len(topics) != 3 or not re.fullmatch(r'0x[0-9a-fA-F]{64}', log.get('data', '')):
                self.note('NFT/non-standard Transfer logs are not represented as fungible token transfers.')
                continue
            if log.get('transactionHash', txid).lower() != txid.lower() or log.get('blockHash', tx['blockHash']) != tx['blockHash']:
                raise ValueError('EVM log identity mismatch.')
            if not all(re.fullmatch(r'0x0{24}[0-9a-fA-F]{40}', topic) for topic in topics[1:]):
                raise ValueError('Invalid indexed ERC20 address.')
            contract = log['address'].lower()
            token = metadata.get((contract, tx.get('blockNumber')), {})
            decimals = token.get('decimals')
            self.transfer(txid, 'log/' + str(hexint(log['logIndex']) if 'logIndex' in log else i),
                          '0x' + topics[1][-40:].lower(), '0x' + topics[2][-40:].lower(), hexint(log['data']), decimals,
                          time, source, uri, asset='erc20:' + contract, source_ids=token.get('source_ids', []),
                          edge_semantics='token_event', amount_basis='Emitted Transfer event; token symbol and economic value are not authenticated.')
            if decimals is None:
                self.note('Precision is unknown for some tokens. Their amounts are shown in raw units, without assuming decimals=18.')

    def indexed_evm(self, row, stream, source, uri, index):
        """Indexer observations are not fabricated RPC receipts or execution logs."""
        txid = row['hash'].lower()
        sender = row.get('from', '').lower()
        recipient = (row.get('to') or row.get('contractAddress', '')).lower()
        if row.get('isError') not in (None, '', '0') or row.get('txreceipt_status') not in (None, '', '1'):
            self.note('Failed indexed EVM records remain in raw evidence and are excluded from fund flows.')
            return
        if stream in ('native', 'internal') and row.get('isError') != '0':
            self.note('Failed or unknown-status indexed EVM values are not shown as receipts.')
            return
        if stream == 'internal' and row.get('type') not in ('call', 'create', 'create2', 'suicide'):
            self.note('Non-value/unsupported trace types remain raw evidence, not internal transfers.')
            return
        if not sender or not recipient or int(row['value']) == 0:
            return
        timestamp = iso(int(row['timeStamp']))
        native_asset = 'native:POL' if self.chain == 'polygon-mainnet' else 'native:ETH'
        if stream == 'erc20':
            decimals = row.get('tokenDecimal')
            decimals = int(decimals) if isinstance(decimals, str) and re.fullmatch(r'[0-9]{1,2}', decimals) and int(decimals) <= 36 else None
            asset = 'erc20:' + row['contractAddress'].lower()
            # tokentx does not guarantee logIndex. Do not invent a canonical event ID
            # or collapse identical legitimate transfers in one transaction.
            locator = 'indexed-erc20/' + source['id'] + '/' + str(index)
            semantics = 'indexed_token_event'
            self.note('Indexed ERC20 rows lack guaranteed log indexes: event identity across overlapping runs is unresolved. Do not add overlapping collections. Token metadata and statusRep do not prove asset safety or execution status.')
        else:
            decimals, asset = 18, native_asset
            locator = 'native' if stream == 'native' else 'trace/' + row['traceId']
            semantics = 'indexed_native_transfer' if stream == 'native' else 'indexed_internal_transfer'
        self.transfer(txid, locator, sender, recipient, row['value'], decimals, timestamp, source, uri,
                      asset=asset, edge_semantics=semantics,
                      confirmed=stream != 'erc20' or row.get('txreceipt_status') == '1',
                      amount_basis='Provider-indexed observation, not independently verified by receipt/trace replay.')
        if stream == 'erc20' and row.get('txreceipt_status') != '1':
            self.note('Execution status is unknown for indexed token events without a successful receipt status. These observations are not confirmed receipts.')
        self.note('Etherscan source exhaustion covers only the declared block range and endpoint. Internal traces are provider interpretations; do not sum native calls and internal legs as independent economic funding.')

    def tron(self, tx, source, uri, info=None, confirmed=False):
        if not confirmed:
            return
        if not tx.get('ret') or any(row.get('contractRet') != 'SUCCESS' for row in tx['ret']):
            self.note('Failed TRON transactions are not shown as receipts.')
            return
        txid = tx['txID']
        timestamp = (info or {}).get('blockTimeStamp', tx.get('block_timestamp'))
        for i, contract in enumerate(tx.get('raw_data', {}).get('contract', [])):
            value = contract.get('parameter', {}).get('value', {})
            if contract.get('type') == 'TransferContract':
                self.transfer(txid, f'contract/{i}', tron_address(value['owner_address']), tron_address(value['to_address']),
                              value['amount'], 6, iso(timestamp / 1000), source, uri, asset='native:TRX', symbol='TRX', edge_semantics='native_transfer')
        if info and info.get('receipt', {}).get('result') == 'SUCCESS':
            for i, log in enumerate(info.get('log', [])):
                topics = log.get('topics', [])
                if len(topics) != 3 or topics[0].lower() != TRANSFER or not re.fullmatch(r'[0-9a-fA-F]{64}', log.get('data', '')):
                    continue
                if not all(re.fullmatch(r'0{24}[0-9a-fA-F]{40}', value) for value in topics[1:]):
                    raise ValueError('Invalid TRC20 indexed address.')
                self.transfer(txid, f'log/{i}', tron_address(topics[1][-40:]), tron_address(topics[2][-40:]),
                              int(log['data'], 16), None, iso(timestamp / 1000), source, uri,
                              asset='trc20:' + tron_address(log['address']), edge_semantics='token_event')
            self.note('TRC20 events are decoded from execution logs; unknown precision is not replaced with decimals=6 or 18.')

    def trc20(self, row, source, uri, index):
        if row.get('type') != 'Transfer':
            self.note('TRC20 approvals and other non-transfer events are excluded from fund flows.')
            return
        token = row.get('token_info', {})
        if ('token_id' in row or 'tokenId' in row or
                str(token.get('type', row.get('token_type', ''))).upper() in ('TRC721', 'TRC-721', 'TRC1155', 'TRC-1155')):
            self.note('Indexed TRON NFT transfers are not represented as fungible receipts.')
            return
        decimals = token.get('decimals')
        if isinstance(decimals, str) and re.fullmatch(r'[0-9]{1,2}', decimals):
            decimals = int(decimals)
        if type(decimals) is not int or not 0 <= decimals <= 36:
            decimals = None
            self.note('Precision is unknown for some TRC20 tokens: raw units are displayed, not a decimal amount.')
        if not token.get('address'):
            self.note('A TRC20 record without a contract address is excluded from the graph: a ticker does not identify an asset.')
            return
        contract = tron_address(token['address'])
        self.transfer(row['transaction_id'], 'indexed-event/' + source['id'] + '/' + str(index), tron_address(row['from']), tron_address(row['to']), row['value'],
                      decimals, iso(row['block_timestamp'] / 1000), source, uri, asset='trc20:' + contract,
                      edge_semantics='indexed_token_event', amount_basis='Provider-indexed event; metadata and symbol do not authenticate the asset.')

    def xrpl(self, row, source, uri):
        from review import delivered_xrp_amount
        tx = row.get('tx_json', {})
        delivered = delivered_xrp_amount(row)
        if not delivered:
            if tx.get('TransactionType') == 'Payment':
                self.note('An XRPL Payment without a successful validated delivered_amount is not shown as a receipt; DeliverMax is not used.')
            else:
                self.note('XRPL non-Payment effects (trust lines, offers, fees, reserves) remain in evidence and are not shown as ordinary transfers.')
            return
        if delivered['asset'] == 'XRP':
            raw, decimals, asset = delivered['amount_raw'], 6, 'native:XRP'
        else:
            raw, decimals = decimal_units(delivered['amount_decimal'])
            asset = 'xrpl:' + delivered['asset'] + ':' + delivered['issuer']
        time = iso(tx['date'] + 946684800)
        self.transfer(row.get('hash', tx.get('hash')), 'delivered', tx['Account'], tx['Destination'], raw, decimals, time, source, uri,
                      asset=asset, symbol=delivered['asset'], edge_semantics='delivered_payment',
                      destination_tag=tx.get('DestinationTag'), source_tag=tx.get('SourceTag'),
                      amount_basis='Amount delivered to the recipient; in a currency exchange, this is not the amount/asset debited from the sender.')
        self.note('XRPL tags route payments within a shared account; they are not customer identities. Delivered amount does not prove the economic source or original asset of a cross-currency Payment.')


def normalize(directory, result):
    sources, evidence, payloads = load_sources(directory)
    command = result.get('command', 'btc-tx' if result.get('chain') == 'bitcoin-mainnet' else '')
    chain = 'bitcoin-mainnet' if command.startswith('btc') else 'tron-mainnet' if command.startswith('tron') else 'xrpl-mainnet' if command.startswith('xrpl') else result.get('chain', 'unknown') + '-mainnet'
    n = Normalizer(chain)
    if result.get('history_status'):
        n.note('Collection history status: ' + result['history_status'] + '. ' + result.get('coverage', 'Source-specific coverage only.'))
    if result.get('streams'):
        for name, stream in result['streams'].items():
            n.note('History stream ' + name + ': ' + stream.get('history_status', 'unknown') + '.')
    receipts, blocks, metadata = {}, {}, {}
    for source, request, payload, uri in payloads:
        method, value = request.get('method'), payload.get('result') if isinstance(payload, dict) else None
        if method == 'eth_getTransactionReceipt' and isinstance(value, dict):
            receipts[value['transactionHash'].lower()] = (value, source, uri)
        if method in ('eth_getBlockByHash', 'eth_getBlockByNumber') and isinstance(value, dict):
            blocks[value['hash']] = value
        if method == 'eth_call' and isinstance(value, str):
            params = request.get('params', [])
            if len(params) == 2 and params[0].get('data') == '0x313ce567':
                try:
                    dec = hexint(value)
                    if dec <= 36:
                        metadata[(params[0]['to'].lower(), params[1])] = {'decimals': dec, 'source_ids': [source['id']]}
                except ValueError:
                    pass
    for source, request, payload, uri in payloads:
        method = request.get('method')
        value = payload.get('result') if isinstance(payload, dict) else None
        try:
            if command.startswith('btc'):
                txs = payload if isinstance(payload, list) else [payload] if isinstance(payload, dict) and payload.get('txid') else []
                for tx in txs:
                    n.btc(tx, source, uri)
            elif command.startswith('evm'):
                indexer = source.get('indexer')
                if indexer:
                    from collection import HISTORY_ACTIONS, history_row
                    stream = next((name for name, action in HISTORY_ACTIONS.items() if action == indexer.get('action')), None)
                    if stream and isinstance(payload, dict) and payload.get('status') == '1' and isinstance(value, list):
                        for index, row in enumerate(value):
                            history_row(row, stream, indexer['address'], int(indexer['startblock']), int(indexer['endblock']))
                            n.indexed_evm(row, stream, source, uri, index)
                    continue
                candidates = [value] if method == 'eth_getTransactionByHash' else value.get('transactions', []) if method == 'eth_getBlockByNumber' and isinstance(value, dict) else []
                for tx in candidates:
                    if not isinstance(tx, dict):
                        continue
                    if command == 'evm-address' and method != 'eth_getTransactionByHash' and result['address'].lower() not in (str(tx.get('from')).lower(), str(tx.get('to')).lower()):
                        continue
                    bundle = receipts.get(tx.get('hash', '').lower())
                    if not bundle:
                        continue
                    receipt, receipt_source, receipt_uri = bundle
                    block = blocks.get(tx['blockHash'], {})
                    timestamp = block.get('timestamp', tx.get('blockTimestamp'))
                    if timestamp is None:
                        n.note('EVM block time is missing; events are not placed on the timeline until the block header is obtained.')
                        continue
                    n.evm(tx, receipt, iso(hexint(timestamp)), receipt_source, receipt_uri, metadata)
            elif command == 'tron-address' and isinstance(payload, dict) and payload.get('success') is True:
                token_stream = '/transactions/trc20' in source['url']
                for index, row in enumerate(payload.get('data', [])):
                    if token_stream:
                        n.trc20(row, source, uri, index)
                    else:
                        n.tron(row, source, uri, confirmed=True)
            elif command == 'tron-tx' and source['url'].endswith('/gettransactionbyid'):
                info_bundle = next(((s, p, u) for s, _, p, u in payloads if s['url'].endswith('/gettransactioninfobyid')), None)
                if info_bundle:
                    info_source, info, info_uri = info_bundle
                    if info.get('id', '').lower() != payload.get('txID', '').lower():
                        raise ValueError('TRON execution-info identity mismatch.')
                    n.tron(payload, info_source, info_uri, info=info, confirmed=True)
                else:
                    n.note('TRON execution info is missing; executed amounts and time cannot be established.')
            elif command.startswith('xrpl') and isinstance(value, dict):
                for row in value.get('transactions', [value] if method == 'tx' else []):
                    n.xrpl(row, source, uri)
        except (ValueError, KeyError, TypeError, AttributeError, InvalidOperation, OverflowError) as error:
            # Missing/unsupported semantics remain explicit, not fabricated values.
            n.note('Part of response ' + source['id'] + ' not normalized: ' + str(error))
    if command == 'evm-address':
        # A discovered router transaction may include unrelated token movements.
        # Keep only the subject's direct native/event legs, not the whole receipt.
        target = result['address'].lower()
        n.transactions = {key: tx for key, tx in n.transactions.items() if target in (tx['from'].lower(), tx['to'].lower())}
        n.flows = [flow for flow in n.flows if flow['transaction_id'] in n.transactions]
        keep_nodes = {tx[key] for tx in n.transactions.values() for key in ('from','to')}
        n.nodes = {key: node for key, node in n.nodes.items() if key in keep_nodes}
        keep_evidence = {eid for tx in n.transactions.values() for eid in tx['evidence_ids']}
        n.evidence = [item for item in n.evidence if item['id'] in keep_evidence]
    evidence.extend(n.evidence)
    return {'chain': chain, 'sources': sources, 'evidence': evidence, 'nodes': list(n.nodes.values()),
            'transactions': list(n.transactions.values()), 'flows': n.flows, 'limitations': n.notes}
