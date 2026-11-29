# Attribution sources and verification

## Automatic checks

The investigation command checks OFAC SDN and available GoPlus address intelligence automatically.
GoPlus covers the subject and ranked, evidence-linked counterparties on supported EVM networks.
Standard checks at most four targets. Deep checks at most nine targets.
Transaction screening selects observed endpoints when no subject account exists.
Unsupported networks, failed requests and omitted material targets remain explicit in `attribution_coverage`.
An unavailable provider does not stop other checks. A missing label does not mean LOW risk.

Set optional `GOPLUS_ACCESS_TOKEN` in the process environment. Never put credentials in case JSON, URLs or report text.
The adapter sends the token in the Authorization header. It never saves that header.
The documented token service can issue a token from application credentials. Automatic token issuance is outside this release.
The existing `--goplus` option adds legacy explicit checks. Automatic checks do not require this option.


## Public source review

Use the agent environment's public search tool when it is available. If search is unavailable, examine known public URLs when network access permits it. Record the search limit. Do not report clearance in the absence of public research.

For a material counterparty, record the exact identifier and network from the primary source. Distinguish a court allegation from a court finding. Save the original publication or record why it is unavailable. Record the paragraph or page, date, URL and digest in the evidence.

Keep the chain response for the exact transfer. Specify the direction, event or outpoint, and relevant amount. For a Bitcoin transaction with multiple inputs and outputs, do not allocate inputs to individual outputs without evidence. Report materiality within the reviewed scope. Use `analyze.py` after review. A documented association does not establish personal guilt or current control.

## Normalized assertions

Each `attribution_findings` row retains:

- Address, chain and canonical network-scoped identity.
- Entity or provider label and category.
- Source ID, provider and original source reference.
- Retrieval time, check time and publication time when supplied.
- Evidence references, confidence, verification and attribution type.
- Source family, exposure type, freshness and limitations.

`official_record` means an exact official dataset record. It does not resolve legal applicability.
`provider_claim` means a provider assertion. `user_report` means an allegation.
`independently_verified` requires primary evidence review. Repeated labels do not assign this status automatically.
Heuristics remain hypotheses. Missing information remains unknown.

OFAC currency annotations constrain network interpretation. ETH annotations do not establish every EVM deployment.
An address listed as a counterparty is not a direct listing of the subject.
Provider sanctions flags are associations, not official exact matches.
Indirect exposure needs a specific evidence-backed path. It is not inferred from label proximity.

## Reconciliation

`attribution_reconciliation` groups only the same canonical network and address.
It retains all source assertions and dates. It does not select the most alarming result.
Conflicting polarity or entity claims for the same category remain unresolved.
Different categories alone are not a contradiction. Unknown upstream origin remains `not_established` independence.
Two OFAC mirrors share the `OFAC-SDN` source family.
Independent provider names do not establish independent underlying evidence.
Only dated, reviewed primary assertions with distinct declared families can record corroborated categories.
This does not automatically increase risk or convert allegations into facts.

Unknown publication time differs from fresh retrieval. Dates over 30 days old are marked stale for review.
This review threshold is not a provider SLA or proof that a newer label is accurate.
Future dates remain unverified.

## Findings and boundaries

The existing findings section shows the observed label, its meaning, the funds link, reliability and unknowns.
Every projected assertion has evidence and source references. It does not automatically change the overall risk verdict.
Risk Level, Evidence Confidence and Data Coverage remain separate.
A shared vault, CEX pool, DEX or bridge label does not transfer other users' risk to the subject.
No heuristic marks an address as fraudulent from unusual activity alone.

For SoF, distinguish observed transfers from economic origin. Stop allocation at unresolved pooled or custodial boundaries.
Request relevant exchange deposits, trades and withdrawals, wallet records or purchase documents.
Such records need independent authenticity checks. They are not authentic merely because the user supplies them.
