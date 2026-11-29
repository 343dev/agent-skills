# Collectors and verified sources

Implementation: scripts/collect.py + collection.py. Checks: 2026-10-23 and 2026-10-24 UTC. New standards: EIP-20 https://eips.ethereum.org/EIPS/eip-20 (optional decimals, Transfer vs Approval); TRON public hex/Base58Check https://developers.tron.network/docs/account; TRON execution info https://developers.tron.network/reference/gettransactioninfobyid. These were read before implementing the new decoders. No mandatory paid APIs or keys. All endpoints are fixed; arbitrary URLs/methods from user input are not executed. Input formats are checked, but local address checksum validation is not claimed.

## Implemented coverage

- `btc-tx --txid HASH --out NEW_DIR`: Blockstream Esplora, one transaction.
- `btc-address --address ADDRESS --max-pages 3 --out NEW_DIR`: summary and confirmed chain history, 25 records/page, 1..20 pages; next_cursor. Not mempool history or proof of lifetime history.
- `evm-tx --chain ethereum|polygon|arbitrum|optimism|base --txid 0xHASH --out NEW_DIR`: chain ID, transaction, receipt, block and TXID consistency checks. Preserves status/logs; failed value is not a delivered amount. Standard ERC20 Transfer events are decoded after receipt verification; decimals are requested with read-only eth_call at the historical block, if available. ERC721/nonstandard logs are not presented as fungible transfers. Arbitrary ABI, internal transfers, traces and finality proof are not implemented.
- `evm-address --chain CHAIN --address 0xADDRESS --blocks 5 --out NEW_DIR`: bounded scan of 1..50 recent blocks for direct native transactions with receipts. Additionally runs bounded eth_getLogs with two address topic filters for incoming/outgoing Transfer events, with at most 50 discovered TXIDs with receipts. Metadata enrichment is limited to 50 transactions and 20 contracts per transaction; failures remain unavailable. Standard RPC does not provide lifetime address history: history_status=partial. An empty window does not mean LOW. Full history requires an authorized indexer or independent explorer.
- `tron-address --address ADDRESS --max-pages 3 --out NEW_DIR`: confirmed transactions and a separate TRC20 stream with fingerprint and a frozen upper time bound. The TRC20 endpoint also returns approvals/TRC721: type and token identity must be checked; raw value is not always a fungible receipt.
- `tron-tx --txid HASH --out NEW_DIR`: solidified transaction + execution info, raw contract/logs. Not all contract calls are transfers.
- `xrpl-account --address CLASSIC_ADDRESS --max-pages 3 --out NEW_DIR`: account_tx API v2 with marker and a fixed available ledger range. `xrpl-tx --txid HASH --out NEW_DIR`: tx API v2. SourceTag/DestinationTag are preserved. Tags route within an account; they are not a separate wallet or client identity. Receipt uses only validated successful Payment `meta.delivered_amount`, never an Amount/DeliverMax fallback. Issued assets require an issuer; the account model/reserves and non-Payment effects require separate metadata analysis. First lawfully decode an X-address into classic address/tag with a separate verified tool.
- `ofac --address ADDRESS --chain NETWORK --out NEW_DIR`: existing exact SDN identifier lookup. Not a legal assessment or complete sanctions coverage.

Results preserve chain-specific payloads, unified status/coverage and observation envelopes (source_id, time, artifact, SHA-256). source.json and raw-NNN.json are primary evidence. `prepare_report.py` verifies artifact hashes and normalizes supported executed transfers into the graph/timeline: BTC input/output through transaction nodes, native EVM, ERC20 logs, TRON/TRC20, XRPL delivered payments. This is not automatic attribution or UTXO allocation. Unknown token precision remains null: raw units are displayed. A corrupted hash or artifact path outside the directory blocks report construction. A partially completed request on failure does not become a complete successful dataset; raw pages remain for reanalysis.

## Documentation and terms

Relevant methods/sections of official documentation were read; reading every API manual in full is not claimed:

- Esplora: https://github.com/Blockstream/esplora/blob/master/API.md — satoshi, paging by 25, confirmed/unconfirmed separated. The public service offers no SLA or guaranteed quota; do not perform bulk scraping. For higher loads, use your own Esplora and the operator's terms.
- Ethereum: https://ethereum.org/en/developers/docs/apis/json-rpc/ — hex quantities, getTransactionByHash/getTransactionReceipt/getBlockByNumber, execution status. Public RPC endpoints: ethereum-rpc.publicnode.com, polygon.drpc.org, arb1.arbitrum.io/rpc, mainnet.optimism.io, mainnet.base.org. Free access does not equal an SLA/unlimited commercial license. For production, verify the specific operator's current terms; RPC may limit load.
- TRON: https://developers.tron.network/reference/get-trc20-transaction-info-by-account-address — 200/page, fingerprint with all other parameters unchanged, approvals/TRC721; https://developers.tron.network/reference/rate-limits — restrictions change, keyless access may be limited. Mainnet api.trongrid.io (documentation examples sometimes use Shasta: it is not used as mainnet). A 100k/day quota is not promised.
- XRPL: https://xrpl.org/docs/references/http-websocket-apis/public-api-methods/account-methods/account_tx ; https://xrpl.org/docs/concepts/payment-types/partial-payments ; https://xrpl.org/docs/references/http-websocket-apis/public-api-methods/transaction-methods/tx ; https://xrpl.org/docs/tutorials/public-servers — account_tx ledger range, API v2, delivered_amount. Endpoint xrplcluster.com does not guarantee complete historical availability/SLA.
- OFAC: https://ofac.treasury.gov/sanctions-list-service — SDN.XML PublicationPreview export, snapshot date required. An exact match does not prove ownership on every network or applicability of all regimes.

All collectors: timeout 25s, at most 3 attempts, bounded body 64MiB, retry/backoff with jitter, Retry-After respected (over 30s → stop), permanent 4xx without retry. An application error is not a successful empty response. Raw HTTP error artifacts are preserved separately; they may contain untrusted data. Legacy public collectors do not require keys. Etherscan V2 requires an optional user-supplied `ETHERSCAN_API_KEY` environment variable to enable indexer mode. Its official API requires a query credential on the HTTPS wire; persisted request URLs redact that credential. The key is not copied into resume state or result metadata. Raw provider bodies are retained verbatim and remain sensitive if a provider echoes credentials. Do not publish raw artifacts without review. Do not bypass authorization restrictions.

## Additional security providers

No fictitious adapters are included. GoPlus address_security/supported_chains were studied: public chain support does not guarantee authorization for a specific screening endpoint or its commercial terms; application code 5000 does not mean no-match. Chainabuse and TRM require authorized access/credentials not provided in this run. OpenSanctions BY-NC is not a free license for business compliance. Explicitly state their absence as not_queried/unsupported, not “no matches”. For current limitations, see references/sources.md and primary sources as of the investigation date.

## Live verification

For results and limits from live investigations, see [release readiness](release-readiness.md).


## Etherscan V2 bounded address history (2026-10-24)

The original `evm_address(c, chain, address, blocks, token_events=False)` API and the default `--blocks` scan remain unchanged. Indexer mode is explicit and separate; it does not silently run a block scan when the key, plan or source is unavailable. No paid service is mandatory for the other collectors. Free Etherscan access still requires a valid key, and free-chain availability depends on the plan.

```bash
# Set ETHERSCAN_API_KEY securely in the environment before these commands.
python scripts/collect.py evm-address --history indexer --chain ethereum \
  --address 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 \
  --start-block 0 --end-block 20000000 --max-pages 3 --page-size 100 --out /tmp/history-1
python scripts/collect.py evm-address --history indexer --chain ethereum \
  --address 0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045 \
  --start-block 0 --page-size 100 --resume /tmp/history-1/resume.json --out /tmp/history-2
```

The fixed endpoint is `https://api.etherscan.io/v2/api`; `chainid` comes from the existing five-chain mapping. Independent `native`, `erc20`, and `internal` streams use `account/txlist`, `account/tokentx`, and `account/txlistinternal`. All requests use ascending order and an inclusive frozen block range. Without `--end-block`, exactly two startup RPC calls check the chain and obtain the height. There are no per-row RPC calls, receipt enrichments, unbounded scans or indexer-to-RPC history fallback. Each stream is limited to 1..20 pages per run and 1..1000 records per page. The implementation conservatively stops at a 10000-record window per stream/range. For a larger dataset, collect narrower independent block ranges. A full final page is partial until a subsequent short/empty page establishes source exhaustion.

`resume.json` is atomically replaced after each validated page. It binds provider, chain, lowercase address, page size, start/end blocks, next page and previously seen page digests. Invalid scope/cursors fail before network access. Application errors and repeated pages do not advance the checkpoint. Each resumed output is a **delta**: preserve all earlier directories, raw responses and source logs. It does not import prior evidence or retrospectively claim it was collected in the new run. Resume state is local operational metadata, not cryptographic proof of a provider snapshot. Pinned height does not freeze reorgs or later index corrections; re-run finalized narrow ranges if stable auditing is required. Do not combine overlapping collections by adding amounts.

Each stream reports `exhausted_for_source`, `partial` or `unavailable`, along with the next page, successful-page count, error and limit reason. The combined history is exhausted only if all three streams are exhausted. Even an exhausted range is not proof of lifetime completeness, source-of-funds, sanctions clearance or finality. A failed stream remains explicit while successful pages from other streams are retained. An all-stream failure gives top-level status unavailable and exit code 2. Missing key fails without RPC calls. Source logs and raw artifacts remain available after failures.

HTTP retry limits remain unchanged. Indexer requests are additionally paced by 0.6 seconds, with at most three attempts for recognized HTTP-200 rate-limit errors and bounded exponential waits. Arbitrary NOTOK/auth/plan responses are not treated as empty history or endlessly retried. Only the documented `status=0`, `message=No transactions found`, empty-list result is accepted as a no-record response. Quotas are shared across processes/accounts; this local pacing does not guarantee that a provider accepts every request.

### Normalization semantics and reviewed chains

- Native indexed values require explicit `isError=0` and no failed receipt-status claim. Failed or unknown execution values are not receipts.
- ERC20 records are provider-indexed events, not invented RPC receipts. `tokenDecimal` is optional untrusted precision; unknown precision stays null. Contract address identifies the asset; ticker, token reputation `statusRep` and USD value are not execution status or safety evidence. `tokentx` does not guarantee a log index. Records without canonical log identity use source-local locators, preserve identical legitimate events and are not automatically deduplicated across overlapping runs.
- Internal values require explicit success and a supported value-bearing trace type; delegatecall/staticcall are not funding flows. Trace IDs distinguish internal legs. Provider traces are not replayed and must not be summed with parent calls as independent economic funding.
- BTC confirmed pagination was reviewed against Esplora. Confirmed-only history, a 25-record cursor, separate mempool statistics and transaction-node UTXO modeling remain intact; no demonstrable allocation defect required a change. No common-input/change ownership inference was added.
- TRON documentation explicitly includes approvals and TRC721 in the indexed TRC20 endpoint. Normalization now excludes explicitly NFT-marked/token-ID rows as well as non-Transfer records. Rows without an NFT marker remain provider classifications, not independent fungibility proofs. Both address streams now share one frozen upper timestamp; fingerprint parameters remain unchanged within each stream. The existing solidified transaction-body and wallet execution-info API pair is preserved; it is not an independent finality proof.
- XRPL account history now rejects duplicate TXIDs, unvalidated entries and ledger indexes outside the pinned range. API v2 tags and successful validated Payment `delivered_amount` semantics remain unchanged: never use Amount/DeliverMax as a receipt fallback. Server-range exhaustion is not complete ledger history.

### Official documentation read for this change

Retrieved relevant endpoint parameter/response sections on 2026-10-24:

- https://docs.etherscan.io/api-reference/endpoint/txlist — pagination, block bounds, normal execution fields, and status=0 ambiguity.
- https://docs.etherscan.io/api-reference/endpoint/tokentx — contract identity, token precision, and `statusRep` as token reputation rather than execution success.
- https://docs.etherscan.io/api-reference/endpoint/txlistinternal — trace ID, internal call type, creation and error fields.
- https://docs.etherscan.io/resources/rate-limits — plan-specific limits and selected-chain free access; quotas can change.
- https://developers.tron.network/reference/get-trc20-transaction-info-by-account-address — approvals/TRC721, max 200 records, fingerprints with unchanged parameters.
- https://xrpl.org/docs/references/http-websocket-apis/public-api-methods/account-methods/account_tx — validated history, ledger bounds and stable pagination markers.

### Verification: fixtures versus live checks

A real public Etherscan V2 request was attempted at **2026-10-24T15:52:57Z**, without credentials, for Ethereum address `0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045`, `txlist`, blocks 0..10, page 1, offset 1. HTTP 200 returned exactly `{"status":"0","message":"NOTOK","result":"Missing/Invalid API Key"}`. This confirms public connectivity and the need for authorization, **not successful live history collection**. No authorized key was available; live native/ERC20/internal pagination and resume remain unverified. The response is recorded here as a smoke observation, not stored as a hashed collection artifact or substituted for test fixtures.

A separate live Esplora summary request for `1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa` returned HTTP 200 with matching address and chain/mempool statistics on the same date. This checks summary connectivity only, not paginated history or normalization. Earlier live-run claims above describe earlier work and are not new validation of the indexer implementation.
