# Reliable evidence integration (v1.5)

Read this reference before protocol tracing, counterparty expansion, or graph merging.

## Request selection

`thorchain.discover` uses a bounded queue. Standard permits 12 request attempts. Deep permits 40.
Retries consume the same budget. A request can retry at most twice after its first attempt.
HTTP 429 and selected server errors use bounded delays. Each query has one queue key.

For a one-request budget, query the subject. With a larger budget, check source health and network state first.
Query the subject address before incidental addresses and secondary transaction hashes.
Discovered inbound references move their THORNode status checks ahead of further expansion.
Memo and protocol hints prioritize remaining TXID candidates. These hints never establish a swap.
Request another page only when the response indicates more rows. Standard and Deep also limit address pages.
Health responses are source evidence, not swap evidence. Planned outbounds are not executed transfers.

Inspect `protocol_coverage`: attempts, budget, remaining queries, failures, and status.
A successful bounded window is not full history. Failed queries and unfinished queues mean partial coverage.
No action match does not prove that no swap occurred. API budgets do not measure evidence confidence.

## Account identity

`identity.py` owns account identifiers. The identifier contains the blockchain network and normalized account address.
EVM identities use `eip155` chain IDs. Named EVM networks must agree with an explicit chain ID.
EVM address case does not change identity. UTXO networks remain separate.
Base58 addresses retain case. Bech32 addresses normalize case, but mixed case is invalid.
TRON hex and Base58Check forms resolve to the same account. XRPL classic addresses retain case.
Destination Tags and memos identify recipients separately through `recipient_identity`.
Two tags can belong to one account without identifying the same customer.
XRPL X-address decoding is not implemented. Resolve its classic account and tag before integration.

`canonicalize_report` merges account nodes and rewrites graph endpoints.
Provider assertions remain in `attribution_observations`. Conflicting fields remain in `identity_conflicts`.
Display aliases without validated address syntax do not become EVM account identities.
Unknown networks and unresolved endpoint syntax must remain visible gaps.

## Action identity and observations

Use the event identity and conservative candidate rules in [THORChain collection](thorchain.md#logical-action-identity).
Status, outbound contents, and the response digest do not form a protocol event key.
A response digest identifies an observation. Keep its source, time, status, transaction references, and raw artifact.
An action without reliable inbound references remains observation-scoped.
Ambiguous rows with the same key cannot establish that two observations describe one operation.
Interior rows without an event ID remain candidates. Their changed observations cannot establish confirmed action continuity.

Reconcile observations without discarding previous evidence. Keep execution state separate from native-chain confirmation.
Midgard and THORNode differences require review. A status endpoint is corroboration, not an independent swap.
A refund is a distinct protocol operation when the API identifies it that way.
Do not force a refund row into a swap identity without an explicit protocol mapping.

## Counterparty integration

Rank amounts within each asset. Combine ordinal relevance, frequency, and time context rather than unlike currency amounts.
Standard and Deep bound depth, collection calls, time, and selected counterparties.
Normalize packets, verify artifact hashes, remap local evidence/source IDs, and validate before adoption.
Merge repeated native events by event identity and retain all supporting evidence.
Packet flows enter the same graph. Record investigation depth and packet limitations.
Provider attribution remains a claim until the required corroboration and network applicability checks succeed.

CEX, bridge, and shared-vault nodes stop automatic recursive collection.
An unknown service can still require manual boundary review. A label-free account is not proof of a private wallet.
Hop distance alone never creates a risk finding. Allocation, direction, timing, amount, and tracing method need separate evidence.
The automatic pipeline leaves economic provenance UNKNOWN unless sufficient reviewed evidence supports another conclusion.

## Continuity and reports

The renderer reuses canonical account nodes. It projects separate inbound transaction, action, and outbound transaction nodes.
Protocol endpoint references remain distinct from native-chain confirmations.
Existing native UTXO transaction nodes are reused when exact network and transaction references agree.
The destination account also receives its later native-chain history. This is graph continuity, not proof of fund allocation.
No direct cross-chain on-chain transfer is inferred. Conflicts and missing confirmations remain visible in action details and limitations.

Preserve the localization workflow. Data narratives can remain English internally.
Complete `presentation.text` in the resolved request language before user-facing rendering.

## Verification and remaining limits

Use `LIVE_VERIFIED`, `FIXTURE_VERIFIED`, `UNVERIFIED`, and `FAILED` separately.
Record UTC time, endpoint, query, response status, artifact digest, and restrictions. Never retain API secrets.
See [release readiness](release-readiness.md) for the scope of live verification.
