# Semantic validation and production publication

Read this reference before evidence review or production publication.
Keep the AML methodology in the existing workflow and risk references.

## Evidence compatibility

`semantic.py` defines an explicit compatibility table. It does not interpret arbitrary observation text.
Evidence IDs can support multiple checks when each use meets the subject and procedure rules.

| Check | Evidence | Additional procedure requirements |
| --- | --- | --- |
| Address sanctions | `screening` | Checked identifiers, regime, mode, dated source, result |
| Address risk | `screening`, `provider_intelligence`, `onchain`, `document` | Evidence for the specified object and network |
| Transaction | `onchain`, `document` | Selected transaction and linked transaction evidence |
| History | `onchain`, `history_analysis` | Analysis method and declared coverage. Completion requires verified range exhaustion |
| Source of Funds | `fund_provenance`, `document` | Verified subject-specific provenance, method, reviewed items, explicit result |
| Cross-chain | `protocol_event`, `onchain` | Completion requires both event and chain evidence, validated mappings, method, and route coverage |

Evidence has `semantic.subjects` with `{object, network}` entries, `semantic.verification`, and `semantic.limitations`.
Screening evidence also records `regimes` and `mode`.
These fields declare observation context. They do not certify that an external source is correct.
Do not relabel OFAC evidence as an economic document.
A provider label cannot prove the economic origin of a specific transfer.
A protocol event does not prove the full route after a swap.

## Scope and status

Subject checks must retain the request object, canonical network identity, and named procedure.
Use a separate scoped investigation for a counterparty. Do not replace the original subject check.
Execution coverage and `sanctions.checked_objects` must agree.
A completed address sanctions check must include the requested address.

`NOT_PERFORMED` has no execution time, evidence, results, or coverage.
`COMPLETED` means that the declared procedure finished, not that every possible AML source was checked.
`PARTIAL` and `FAILED` require visible limitations.
HTTP 200 alone does not establish procedure completion.

A Source of Funds procedure records `procedure.method`, `procedure.reviewed_items`, and `results`.
A completed procedure can return `UNKNOWN`.
Use `source_of_funds.status=unsubstantiated` when the reviewed evidence does not establish economic origin.
Use `not_assessed` when no source procedure occurred.
Do not create a positive source conclusion merely because the procedure finished.

## Sanctions consistency

Positive identifier statuses require concrete matches in the referenced screening observation.
Retain the original official record, entity UID, official identifier, and currency annotation.
Checked identifiers must match those records.
Cross-network matches cannot become exact network matches.
A negative result cannot contain positive matches or use a failed execution.
Counterparty exposure is not an exact subject match.

## Publication gate

Production uses `render(..., mode='production')`. The CLI uses this mode by default.
Real records also use this mode when the Python caller does not specify a mode.
Only explicit diagnostic or synthetic/test views bypass production eligibility.
Diagnostic mode still rejects validation errors. It is not a successful AML publication channel.

Production requires the `1.8` validation profile, acquisition lineage, typed evidence context, and all six status records.
`NOT_PERFORMED` is valid and visible in a limited production report.
`PublicationGateError.issues` contains severity, code, JSON field path, evidence IDs, and explanation.
The gate does not repair data.

Do not publish legacy records that lack current validation data.

## Conclusion integrity

Risk, evidence confidence, coverage, and execution status remain independent.
`summary_claims` records material confirmed finding IDs, sanctions status, source status, and execution statuses.
If present, it must equal the structured report results.
Production executive summaries use validated status classifications, not arbitrary summary prose.
The renderer keeps confirmed sanctions matches visible beside UNKNOWN source results.
Use `presentation.text` for narrative translation. Never translate identifiers or evidence references.

## Recorded HTTP and portable evidence

`collect.fetch` records the endpoint, request method, request body digest, retrieval time, response status, and content digest.
It does not retain authorization headers.
Recorded HTTP retains its original acquisition time and `RECORDED_HTTP` classification.
A replay is not a new `LIVE_VERIFIED` observation.
SHA-256 detects changes to stored bytes. It does not authenticate the original server or prove response truth.

Build bundles with `build_bundle`. Validate the manifest and all evidence after transfer with `validate_package`.
Bundle paths are relative. Local absolute locators, missing files, modified bytes, traversal, symbolic links, and detected secrets are rejected.
The manifest hashes the investigation, report, and raw artifacts. It is not a digital signature.
See [release readiness](release-readiness.md) for publication verification.
