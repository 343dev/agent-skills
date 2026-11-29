# Direct/indirect links and tracing limits

Basis: TRM T3 (all five principles), T2; FATF F1 §§7–10, F2 §234, F3 §§55–58; HMRC H1.

## Terms and hop counting

**Direct exposure:** a verified transfer between the object and an address with substantiated risk attribution, without an intermediate transfer.
**Indirect exposure:** a sequence of at least two transfers through intermediate addresses with verified chronology and an explainable flow relationship.
In this Skill, hop = one transfer edge. A→B: 1 hop, 0 intermediaries. A→B→C: 2 hops, 1 intermediary.
Providers may count differently: always specify both edges and intermediaries.
**Association:** a relationship between addresses/services without proof that the investigated value passed through them. Do not call it exposure of a specific receipt.
**Ownership/control:** a separate claim; a transfer between addresses does not establish a common owner.

## Path analysis matrix

For each path, record:
- Direction relative to the object: inbound/outbound; do not infer source of funds from future outgoing transactions.
- Every TXID, output/log index, addresses, chain, asset/contract, block, UTC time, amount, execution status.
- Direct transfer amount and, separately, an estimate of the amount attributable to the receipt. If the amount cannot be established, write unknown, not 0.
- Share and denominator: for example, 2 BTC out of 10 BTC incoming within a specified window, not a share of an arbitrary current balance.
- Age as of the report date, intervals between edges, attribution status as of the relevant date.
- Turnover and other inputs/outputs of intermediate addresses, likely changes in control, service boundaries and alternatives.
- Mixed-value allocation method and its limitations. FIFO, LIFO, haircut and poison are models, not observed truth.

Many hops do not reduce risk by themselves; a short path does not prove risk. Rapid passage through one-time addresses strengthens continuity but does not establish identity.
Long holding does not “clean” funds. A change of address format/wallet is a weak signal, not proven change of ownership.
Impossible chronology (the source sent funds after the investigated receipt) rules out that path as its origin.

## CEX and pooled funds: a mandatory boundary

Example: hack A→CEX hot wallet E; then E→client C.
Both on-chain edges may be real. However, the conclusion “the client received A's funds” is not established without an internal ledger.
An omnibus wallet mixes assets from different clients; client liabilities and specific exchange UTXOs are different things.
Even close amounts and minutes do not reconstruct off-chain trading, the client account or beneficiary.
In BTC, a spend descendant may show a physical UTXO link to the pool, but not the client's economic SoF.

Report separately:
1. The observed CEX→C withdrawal.
2. Attribution of E to the service and its quality.
3. Risk of the service itself (if the service is sanctioned/substantiated high risk, it is a relevant direct counterparty).
4. The unproven link between the specific client and someone else's deposit.
5. Documents needed to cross the boundary: CEX ledger/trades, deposit/withdrawal IDs, ownership/account evidence, fiat acquisition documents; a lawful request to the service if needed.

Do not assign HIGH solely because someone else made a risky deposit into an ordinary CEX. Without sufficient SoF and coverage, use UNKNOWN, not LOW.
With complete documents, LOW may be possible for the receipt even if the general exchange pool contained other parties' suspicious funds.
If the service itself is substantiated as risky, pooling does not remove that risk.

## DEX, bridge, mixer

**DEX:** investigate router calls, pool transfers and the ultimate recipient within one transaction. A swap may be deterministically reconstructed from logs/traces.
Sending to a common pool does not link the user to every prior LP/trader. Calculate net effects and do not double-count router/pool legs.
**Bridge:** link source lock/burn to destination mint/release using official message ID/nonce/proof, asset mapping and recipient.
Check both networks, finality, fees and relayer. Matching amounts/times are a probabilistic hypothesis, not confirmation of a bridge link.
**Mixer/CoinJoin:** inputs/outputs may be observable, but their mapping is often uncertain. Do not attribute a specific output to a specific input without additional evidence.
If mapping is absent, stop the evidentiary trace and show possible branches as hypotheses, not a “tainted balance” calculation.

## Dusting, poisoning, spoofing and non-transfer interactions

An unsolicited small receipt, zero-value token event, approval, gas sponsorship, contract call or same-named token does not equal receipt of criminal proceeds.
First establish an actual value change and direction. Check fake tokens, decimals, contract and execution result.
For sanctions-related dust, record the actual exact match/transfer and escalate legal applicability: a small amount does not create a sanctions safe harbor.
At the same time, do not call the recipient an accomplice or assign CRITICAL to their overall AML history solely because of an unwanted transfer.

## Arithmetic without false precision

Preserve raw integer units and decimals; calculate with Decimal, not binary float.
Do not sum different assets without a separately stated price source/time. Do not assume USDT/USDC are unconditionally exactly USD 1.
Deduplicate by chain+TXID+event/output. Separate self-transfers; gross flow, net flow and balance are different metrics.
During split/merge, do not replicate the same original amount across all paths. Total attributable amount cannot exceed available value after fees.
Mixed account funds have no unique on-chain allocation. Show a range/model only if its limitations can be justified; otherwise attributable amount = unknown.
Size and share are significance factors, not a universal legality threshold. Risk is not calculated as a percentage of “dirty” funds.
