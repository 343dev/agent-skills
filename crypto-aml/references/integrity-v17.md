# Evidence integrity and screening scope

Read this reference before you build a real record, replay saved HTTP data, or publish a report.

## Origin

Use `investigation_record.new_record` for a new investigation. It starts with empty evidence and findings.
The constructor accepts `LIVE`, `SYNTHETIC_DEMO`, `TEST_FIXTURE`, or `RECORDED_HTTP`.
An origin is a declaration of acquisition, not proof that a claim is true.
`collect.fetch` declares live acquisition. Normalized legacy responses without origin remain test fixtures.
Do not change a fixture origin to make a live report pass validation.

Each source and observation has an origin, scope, and timezone-aware acquisition or observation time.
Real investigations accept live acquisition and recorded real HTTP only. Evidence must have the same origin as its source.
Recorded HTTP must retain the original HTTPS URL, original retrieval time, SHA-256, and `recorded_from` acquisition reference.
A local OFAC XML replay requires an adjacent `FILE.xml.provenance.json` with the original source URL, retrieval time, and SHA-256.
Reading a file now does not establish that the list is current.
Synthetic demonstrations retain the visible demo banner. Test fixtures are not real investigations.

## Execution log

`checks` is the authoritative execution log. Address and transaction risk assessments remain separate policy conclusions, not a record of individual lookups.
The six check types are:

- `address_sanctions`: specified identifiers against the named list snapshot.
- `address_risk`: provider labels and risk signals for specified addresses.
- `transaction`: the selected transaction and its evidence.
- `transaction_history`: observed address history in the declared range.
- `source_of_funds`: economic origin of the specified funds.
- `cross_chain`: evidence-backed protocol tracing.

Each entry records the object, network, scope, status, source IDs, evidence IDs, execution time, coverage, limitations, and results.
Use `NOT_PERFORMED`, `COMPLETED`, `PARTIAL`, or `FAILED`. A completed check covers only its declared scope.
`FAILED` is not a negative result. Incomplete history is `PARTIAL`, not complete.
Automatic acquisition does not complete economic source review. Unrecorded cross-chain review remains `NOT_PERFORMED` even when protocol candidates exist.
Use `record_check` after you review protocol evidence. Retain protocol limitations and custodial boundaries.

A sanctions match and UNKNOWN economic source can coexist. Show the match prominently.
No match in a specified list is not proof of safe funds. Missing data cannot support LOW.

## Validation

Run `review.py validate investigation.json` before publication. The renderer also runs validation.
`validation_issues` returns severity, code, field, evidence IDs, and message.
ERROR blocks rendering. WARNING records a valid but limited check. INFO adds context.
The validator checks source and evidence references, declared acquisition lineage, timestamps, executed scope, graph consistency, policy gates, and common secret fields.
It cannot establish whether an external attribution is true. It cannot reliably detect every false statement in free text.
Use `presentation.text` for translations. Preserve the underlying evidence and translate the limitations as well as the findings.

## Sanctions applicability

Keep the official address, currency annotation, entity identifiers, and source reference.
`network_applicability` distinguishes `exact_network_match`, `cross_network_identifier_match`, `unknown_applicability`, and `invalid_format`.
An ETH identifier can be relevant on another EVM network, but does not become an official Polygon or Arbitrum list entry.
A text match is not a legal conclusion. Review the network, record date, regime, and relevant ownership rules.
Provider flags remain provider claims. A listed counterparty does not list the subject.

## Screening cache

GoPlus responses are reused within a report using provider, canonical network, canonical address, screening type, and request parameters.
The default cache TTL is 300 seconds. Use `force=True` or an expired TTL to repeat a check.
Failed requests are not negative results and are not reused as successful checks.
A reused result retains the source ID, raw response, retrieval time, and evidence. No database is required.

## Portable output

Standalone HTML includes observations and hashes, not full raw responses. Local paths are not shown.
All visualization libraries remain local inline assets. The report makes no visualization service requests.
For full evidence, call `evidence_package.build_bundle(report, output, base_dir=case_directory)`.
The new directory contains `report.html`, `investigation.json`, `manifest.json`, and hash-named saved responses.
Links inside the package are relative. Copy the directory as a unit.
Use `validate_package` after transfer to check listed hashes, sizes, and evidence references.
Sources must be regular files inside the case directory. Traversal, links, hash mismatch, and known secret fields block packaging.
Do not include credentials or active API content. Secret detection is a guardrail, not a substitute for review.
Raw SDN snapshots can be large. They stay outside the main HTML interface.

## Verification status

Use `LIVE_VERIFIED` only for an actual current request and the check that it supports.
Use `FIXTURE_VERIFIED` for reproducible tests, `UNVERIFIED` for checks not performed, and `FAILED` for failed attempts.
A successful HTTP request does not verify provider label accuracy, upstream independence, or legal applicability.
Record browser and PDF tests separately from data collection tests.
