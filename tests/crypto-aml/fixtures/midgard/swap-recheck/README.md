# Live THORChain swap recheck

Run on 2026-10-29 UTC with Python `urllib.request`, standard TLS verification, and a 20-second timeout. The test used 8 HTTP requests. It did not use a web proxy, credentials, or custom TLS settings. `manifest.json` records request URLs, timestamps, HTTP status, selected response headers, byte counts, and SHA-256 digests. Each listed raw response is stored beside the manifest.

## Requests and result

- `actions-limit-2-type-swap.json`: `GET https://gateway.liquify.com/chain/thorchain_midgard/v2/actions?limit=2&type=swap`, HTTP 200; 2 actions. Midgard returned `count: "-1"`, `meta.nextPageToken: "284476969000000020"`, and `meta.prevPageToken: "284476989000000009"`.
- `actions-limit-20-type-swap.json`: HTTP 200; 20 actions. `count: "-1"` and page tokens are retained in the raw response.
- `actions-by-inbound-txid.json`: exact inbound ID lookup, HTTP 200; one action, `count: "1"`.
- `actions-by-inbound-address.json`: inbound address lookup, HTTP 200; same one action, `count: "1"`.
- `thornode-inbound-status.json`: THORNode status lookup for inbound hash, HTTP 200. It reports inbound finalised, `swap_status.pending: false`, swap finalised, outbound delay complete, and outbound signed.
- `thornode-outbound-status.json`: status lookup for the outbound BTC hash, HTTP 200, but this endpoint returned only `inbound_observed.started: false`; it did not independently confirm that outbound hash.
- `blockstream-outbound-tx.json`: independent BTC lookup, HTTP 200. Its returned `txid` matches the Midgard and THORNode outbound ID, and its transaction outputs include the destination address and 854,896 satoshis.

## Selected actual completed swap

Midgard returned the same action from both filter lookups:

- Status/type: `success` / `swap`; height `28447698`; date field `1793278975143830719`.
- Inbound: `7A8E70E8BD30F8661A40602F9CDDBCEDAAAE27942DE45C0FA11208A9B36A86FB`, address `0x571c40fc50dc2c20bd9564cbea68887d216bb82c`, `ETH.ETH`, amount `30000000`.
- Outbound: `17D7796ED24A7AFF657EA1F1BB6C7FE10D5F65DE29702B9E80D97DB01675B152`, address `bc1qtgk8xzjcf3n950ccmlelu9zhhpdgnc0ya0vny2`, `BTC.BTC`, amount `854896`.
- Other Midgard fields include pools `ETH.ETH` and `BTC.BTC`; streaming swap `true`; `swapSlip: "20"`; `swapTarget: "837467"`; `inPriceUSD: "2341.864728262778"`; and `outPriceUSD: "80599.61151290672"`.
- No `actionKey` field appeared in the observed action objects.

## Limits

This is a runtime observation, not a stable fixture contract. The first two-row response included a pending action with an empty outbound `txID`; use of that response alone would not satisfy completed-swap requirements. The response with limit 20 had `count: "-1"` and pagination tokens, while filtered requests returned numeric-string count `"1"`. Therefore consumers must not assume one count format or infer completeness from the two-row response. Empty Midgard outbound IDs can occur for affiliate/partial outputs even in a successful action; select a concrete nonempty outbound ID carefully. The THORNode lookup by outbound ID did not confirm it, so independent BTC verification is the evidence for that transaction. No ETH receipt query was made because the selected independently checkable outbound transaction was native BTC.
