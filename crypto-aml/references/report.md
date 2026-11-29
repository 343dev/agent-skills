# AML investigation report format

Use the headings below. For a short sanctions-only request, shorten the content but retain scope, sources, limits and UNKNOWN overall AML risk.
State the mode: preliminary screening / scoped investigation / enhanced review. Every mode requires professional judgment and is not a legal certificate.

## 1. Object and parameters

Case ID; report UTC time; reviewer/agent; network/mainnet/chain ID; asset/contract/issuer; address; TXID and output/log/tag; purpose and jurisdiction.
Window, snapshot block/hash/finality; budget, actual volume; exclusions from scope.

## 2. Executive conclusion

Separately: address risk, specific receipt risk, confidence for each, sanctions status, SoF status.
2–4 sentences: confirmed fact, decision significance, limitations, next step. Do not hide UNKNOWN behind a green “no matches”.

## 3. Sources and coverage

Table: source ID | provider/URL/method | queried object | retrieved_at UTC | data/list date | status | coverage/paging | artifact/hash.
Specify unavailable, unused and unsupported sources. A search snippet is not fresh API screening.
For authenticated endpoints, redact keys and PII from URLs/request headers; keep raw artifacts in authorized storage.

## 4. Observations

Table: evidence ID | fact | chain/asset | addresses | TXID/output/log | amount raw/decimals | time/block/status | explorer/source.
Observations do not include an ownership conclusion without separate attribution evidence.
Every material conclusion below references evidence IDs. For a document, a protected artifact ID/hash and reviewer access suffice, rather than a public link containing PII.

## 5. Sanctions and attribution

Table: checked object | exact list match/provider attribution/exposure/no-match/unknown | entity/list/program | effective date | checked dataset/time | evidence | caveat.
Specify regime coverage, 50 Percent Rule/ownership limitations and current/historical applicability.
List disputed or unconfirmed labels separately.

## 6. Source and movement of funds

Chronological flow table; source anchors; supporting economic documents; reconciliation of amounts/fees/exchanges.
SoF vs SoW; confirmed/probable/hypothesis. Separate amounts for multiple assets.

## 7. Direct / indirect exposure

Path ID | direction | edges/intermediaries | amount/attributable amount | share + denominator + window | time gaps | attribution quality | service boundary | evidence.
Show CEX/DEX/mixer/bridge limitations. If the share is unknown, use null/unknown, not 0%.
Do not draw a continuous proven trace where the connection between edges is only a hypothesis.

## 8. Risk factors and interpretations

Finding ID | observation/evidence IDs | fact/probable/hypothesis | interpretation | alternative explanation | alternative checks | significance.
Proven contact and presumed criminal origin are different statements.

## 9. Assessment and recommendations

For each object: category, confidence, rationale/evidence IDs, unresolved questions, proposed action.
Do not calculate a custom numeric score. For provider scores, show original scales separately and explain discrepancies.

## 10. Limitations, stopping and rechecking

Unreviewed branches/periods/networks, missing KYC/CEX ledger, data freshness/quality, errors/quota, finality.
Branch-specific stopping reasons. List specific documents and checks that could change the conclusion.
Rescreening triggers. Disclaimer: no guarantee of funds acceptance, no legal verdict; automatic screening does not replace investigation.

## JSON contract v1

Template: assets/report-template.json. All amounts are strings or null; unknown values are not replaced with zeroes.
All timestamps are ISO 8601 with timezone. Evidence IDs and source IDs are unique; references resolve within the document.
The assessment.evidence_ids fields support the final conclusion; findings/exposures have their own references.

Minimum objects:
- source: id, url, retrieved_at, status (ok/partial/unavailable/unsupported/not_queried/stale), data_as_of, coverage, artifact, sha256.
- evidence: id, source_id, observation, kind (onchain/attribution/document/screening), locator, observed_at.
- assessment: assessed, risk, confidence, rationale, evidence_ids, gates.
- gates: adequate_scope, current_sanctions, relevant_flows_reviewed, sof_sufficient, no_unresolved_material_flags. Values are true/false/null; these are documented reviewer judgments, not automatically proven flags.
- finding: id, statement, epistemic (fact/probable/hypothesis), evidence_ids, alternatives.
- exposure: id, relation (direct/indirect/association), evidence_ids, service_boundary, continuity (confirmed/probable/unknown), attributable_amount, explanation.

The validator permits LOW only when all gates=true and supporting evidence exists.
HIGH/CRITICAL require evidence but can coexist with limitations and gaps.
UNKNOWN permits no evidence and requires a clear rationale. An empty template alone is not a completed investigation.
The validator does not confirm factual truth, legal-list freshness, document quality or coverage completeness.
