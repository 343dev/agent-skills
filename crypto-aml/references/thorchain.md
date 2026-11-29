# THORChain collection

The adapter uses bounded, read-only Midgard and THORNode queries.
For budget rules, canonical accounts, and evidence integration, read [evidence integration](evidence-v15.md).
For results and limits from live investigations, read [release readiness](release-readiness.md).

## Endpoints and schema

Use the public gateways linked by the [official querying guide](https://dev.thorchain.org/concepts/querying-thorchain.html):

- Midgard base: `https://gateway.liquify.com/chain/thorchain_midgard`. Request paths include `/v2`.
- THORNode base: `https://gateway.liquify.com/chain/thorchain_api`.

The current machine-readable schema is available at the Midgard base plus `/v2/swagger.json`.

## Actions and pagination

Query `/v2/actions` by `address` or `txid`. The documented limit maximum is 50.
The response contains `actions` and `meta`. `count` is optional.
`count: "-1"` means that the total is unknown. It is not a failed action response.

For the next request, pass `meta.nextPageToken` as the `nextPageToken` query parameter.
Keep the same address or TXID filter and limit. Do not combine a page token with an offset.
A short page does not prove exhaustion when a next token is present.
Stop at an empty page, an absent next token, a repeated token, or a configured limit.
A repeated token indicates partial collection, not complete history.
Retain the page count, row count, next token, known total, and stop reason in `protocol_coverage.pagination`.
Nonnegative-count offset envelopes remain accepted because the current schema still documents offset queries.

Retries consume request attempts. Health and context queries get one attempt per run.
Action and status requests can retry within the remaining budget.
Timeouts and selected HTTP failures have bounded retries. Retain HTTP status and Retry-After when available.
A successful query does not prove full history or native-chain confirmation.

## Logical action identity

An action has no documented top-level unique ID. Treat inbound TXID as a correlation field, not a unique action key.
The schema defines `meta.prevPageToken` as the first action event ID and `meta.nextPageToken` as the last event ID.
The adapter uses these event IDs for the first and last rows of each page.
For a one-row page, both nonempty tokens must agree before the adapter uses the event ID.
The logical ID contains the THORChain network and event ID. Status and outbound contents do not form this ID.

Interior rows without an event ID receive `inbound_candidate` identity.
An exact response can be deduplicated. Changed candidate observations remain separate and ambiguous.
They cannot establish a confirmed protocol link. Repeated exact candidates can acquire a proven event ID from a later boundary observation.
The adapter does not infer identity from undocumented `id` or `actionId` fields.
An empty or all-zero TXID is not a transaction reference.

Keep raw responses and their digests. Observation history retains time, source, execution status, and transaction references.
Protocol-event observations reconcile pending and completed states without creating a new logical action.
Conflicting terminal states remain explicit. A refund action stays separate unless protocol evidence establishes a common operation.

## Endpoint semantics

Keep integer coin amounts as exact strings in THORChain base units with 8 decimal places.
Keep endpoint affiliate and height fields. Successful actions can contain affiliate outputs without a transaction ID.
Such a record is an unreferenced protocol output, not proof of a pending native transfer.

THORNode `/thorchain/tx/status/{txid}` corroborates an inbound operation.
It is not a general native-chain transaction lookup for arbitrary outbound hashes.
Keep `planned_out_txs`, `out_txs`, and stage fields separate. Planned outputs are not executed transactions.
Ignore empty and all-zero hashes when comparing actual outbound transaction references.

## Evidence and tracing boundaries

Every successful response receives an artifact, retrieval time, and SHA-256 digest.
Failed queries and invalid pages remain unavailable source records. Partial collection never means no swaps.
Protocol actions and native transactions remain separate graph objects.
A confirmed protocol mapping is not ownership proof, native-chain finality, or an economic allocation method.
Verify outbound execution with the native network. Continue through the canonical destination account without inferring ownership.
Never propagate risks from shared vaults or affiliate outputs to individual protocol users.
