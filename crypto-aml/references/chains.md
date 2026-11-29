# Blockchain models and procedures

Methodological support does not imply a complete indexer or intelligence coverage. Always record available data and limitations.
The built-in collector automates only BTC transactions and exact OFAC identifier lookup. Other procedures are performed using the agent's tools with the documented APIs below.

## BTC / UTXO

1. Obtain transaction, status, vin.prevout, vout, values in satoshi and block hash/time.
2. For inputs, investigate the outpoint (previous TXID:vout); for an output, the spending TXID through outspend.
3. Distinguish coinbase from ordinary transfers. Coinbase has no ordinary sender; the reward and subsequent receipts are different flows.
4. Specify the recipient output, fee and other outputs. The total transaction amount is not the receipt at an address.
5. Apply common-input and change heuristics as hypotheses. CoinJoin, PayJoin, batching, multisig and shared custody invalidate naive clustering.
6. UTXO lineage confirms a spend relationship, but not the allocation of each satoshi to an individual output of a mixed transaction.
7. The entire address history is not the entire wallet/HD account history. Do not request an xpub without necessity and consent.

Esplora: GET https://blockstream.info/api/tx/{txid}, /tx/{txid}/outspends, /address/{address}/txs/chain[/{last_seen_txid}].
The last method returns 25 confirmed tx/page. Check the mempool separately; its endpoint is limited and lacks full pagination.
Documentation: https://github.com/Blockstream/esplora/blob/master/API.md . Alternatively, use your own Bitcoin Core/indexer; getrawtransaction may require txindex or blockhash.
Explorer: https://blockstream.info/tx/{txid}, https://blockstream.info/address/{address}.

## Ethereum / EVM

Identifier = chain ID + address. Token = chain ID + contract, not symbol.
1. Check eth_chainId. Obtain eth_getTransactionByHash, eth_getTransactionReceipt and eth_getBlockByHash for timestamp/finality.
2. receipt.status=0x0 means reverted execution: do not count the declared value as a successful receipt. Gas expense may remain.
3. Separate native value, actual token transfers from receipt logs, internal native transfers from traces, approvals and other calls.
4. eth_getLogs requires block ranges and contract/topics filters. Provider block range caps and pagination depend on the service.
5. Standard JSON-RPC does not provide a complete list of an address's transactions. An indexer, explorer API or bounded block scan is required.
6. debug_traceTransaction/trace_* are client extensions, often unavailable on free RPC. Without them, internal value coverage = partial.
7. Decode the ABI of a verified contract; an arbitrary contract can fake an ERC-20 Transfer event. Check the canonical asset contract and balance changes where necessary.
8. Store native/token units as integer strings with decimals. Do not sum NFT transfers as fungible cash flow.
9. For proxy/upgradeable contracts, establish the implementation at the historical block. For account abstraction, distinguish bundler/paymaster from user.
10. For swaps/routers, assess final net effects. The recipient of gas sponsorship is not necessarily the recipient of the investigated token.

Documentation: https://ethereum.org/en/developers/docs/apis/json-rpc/ .
Etherscan V2: https://docs.etherscan.io/ ; use the current documented action, API key and chainid. Do not use obsolete V1.
Ethereum mainnet explorer: https://etherscan.io/tx/{txid}, /address/{address}; choose the relevant explorer for another network.
Archive state queries may be unavailable even when old transactions are available.

## TRON

1. Establish mainnet/Shasta/Nile. A T-address is Base58Check; a hex address has network prefix 41. Use TronWeb/tronpy for conversion rather than manually trimming the string.
2. Obtain the transaction body (gettransactionbyid) and receipt (gettransactioninfobyid). Check ret/contractRet and receipt.result, block, confirmed/solidified status.
3. Separate TRX, TRC-10, TRC-20, TRC-721, internal transfers, resource staking/delegation and approvals.
4. For TRC-20, check contract, event index, value and decimals. The USDT ticker does not establish token authenticity.
5. Account transaction history does not replace TRC-20 history. The latter has separate fingerprint pagination with unchanged filters.
6. Distinguish bandwidth/energy expenses from movement of funds. Energy delegation does not prove common ownership.
7. Convert millisecond timestamps correctly. Do not treat HTTP 200 with Error or success=false as a successful response.

TronGrid mainnet: https://api.trongrid.io (documentation may show Shasta; do not copy a testnet host for mainnet).
Read-only POST /wallet/gettransactionbyid and /wallet/gettransactioninfobyid with {"value":"TXID"}.
Use confirmed node endpoints /walletsolidity/… only after checking support for the required method.
GET /v1/accounts/{address}/transactions/trc20?only_confirmed=true&limit=200; continue using meta.fingerprint and preserve timestamp filters.
Production header TRON-PRO-API-KEY; obtain the key only from the environment, never put it in the report.
Docs: https://developers.tron.network/reference/gettransactioninfobyid ; https://developers.tron.network/reference/get-trc20-transaction-info-by-account-address .
Explorer: https://tronscan.org/#/transaction/{txid}, https://tronscan.org/#/address/{address}.

## XRP Ledger

1. Use a classic address and a separate destination tag. Decode an X-address with the official SDK xrpl-py/xrpl.js; preserve network/tag.
2. Specify the API version. In API v2, tx_json is separate from metadata; fields may differ from v1.
3. Obtain tx and account_tx with binary=false. Check validated=true and meta.TransactionResult=tesSUCCESS.
4. For Payment, use meta.delivered_amount, not Amount/DeliverMax or SendMax. A partial payment may deliver less than the declared maximum.
5. If delivered_amount=unavailable (a historical partial payment), reconstruct it from AffectedNodes or leave the amount UNKNOWN. Do not substitute Amount.
6. XRP is measured in drops (10^6 per XRP). An issued asset is identified by currency+issuer; the name USD/BTC alone does not make it fiat/BTC.
7. DEX/path payments can change currency. Specify the actually delivered currency and balance changes, not a direct XRP trace.
8. A destination tag in an omnibus account identifies routing within the service, but alone does not prove the client's identity.
9. account_tx: record ledger_index_min/max and use marker until completion; the returned range may be narrower than requested because the node has incomplete history.
10. Escrow, PaymentChannel, Checks, AMM and trust-line effects require the relevant transaction type and metadata; do not interpret every tx as a payment.

Read-only JSON-RPC: {"method":"tx","params":[{"transaction":"HASH","binary":false,"api_version":2}]}.
History: {"method":"account_tx","params":[{"account":"r...","ledger_index_min":-1,"ledger_index_max":-1,"binary":false,"limit":100,"api_version":2}]}.
Record the actual range in the first response; request subsequent pages for that range with marker.
Docs: https://xrpl.org/docs/references/http-websocket-apis/public-api-methods/account-methods/account_tx ; https://xrpl.org/docs/concepts/payment-types/partial-payments .
Public servers: https://xrpl.org/docs/tutorials/public-servers . Ripple s1/s2 are designated non-commercial, not for sustained/business use.
For repeated professional use, choose an authorized free plan or your own node. Do not bypass this restriction by changing IP.
Explorer: https://livenet.xrpl.org/transactions/{hash}, https://livenet.xrpl.org/accounts/{address}.

## Unavailable network/mechanism

Show exactly which data is unsupported: history, trace, token, attribution or sanctions coverage.
Preserve the confirmed portion and boundary. Leave the overall source-of-funds conclusion UNKNOWN if a key segment is unavailable.
Do not transfer labels or conclusions between networks based only on a similar address, ticker or simultaneous movement.
