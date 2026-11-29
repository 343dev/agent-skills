# Qualitative risk assessment

This is a transparent Skill policy based on FATF RBA and OFAC, **not an official regulatory scale**.
Levels are not probabilities, criminal verdicts or numerical AML provider scores.

## Two axes and two objects

For each conclusion, specify risk: LOW / MEDIUM / HIGH / CRITICAL / UNKNOWN.
Specify confidence separately: LOW / MEDIUM / HIGH / NOT_ASSESSABLE, with reasons.

Separate address_assessment and transaction_assessment. If an object was not requested, use assessed=false, risk=UNKNOWN, confidence=NOT_ASSESSABLE.
Record sanctions status, SoF status, coverage and workflow state separately. The severity of an individual alert is not the risk of all funds in the wallet.

## Decision in order of evidence

1. **CRITICAL:** confirmed current sanctioned ownership/exact designation of the object itself, or a confirmed urgent dangerous transaction with proven blocked interest. Requires immediate compliance/legal review. Clarify the regime, dates, exemptions and licenses. This does not establish a violation.
2. **HIGH:** a dated official OFAC record identifies the subject address in the same network. This is an address result only. A material direct source from a hack, ransom or fraud can justify HIGH after review. A continuous trace with a strong anchor can also justify HIGH. The trace must not cross an unresolved service boundary. Refer HIGH findings for enhanced due diligence (EDD).
3. **UNKNOWN:** necessary information for the assessed object is missing and the facts do not support a higher-risk conclusion. Examples: only a sanctions no-match is available, history/attribution/SoF is missing, the network is uncertain or an API is unavailable. UNKNOWN does not mean safe.
4. **MEDIUM:** sufficient data exists for a limited assessment, with relevant unresolved indicators/probable links, but without evidence for HIGH. Explain which fact and check can change the decision. Do not turn missing core data into MEDIUM instead of UNKNOWN.
5. **LOW:** sufficient coverage of the stated window/object, fresh applicable sanctions checks, verified relevant flows/attributions, proportionate SoF and no unexplained material indicators. Allowed only for an explicitly defined scope. This is lower observed risk, not absence of risk or a complete check for every crime.

This ordering means that unavailable data does not erase an already proven HIGH/CRITICAL, but prevents an unjustified downgrade to LOW.
A critical match on an unrelated branch does not automatically apply to the entire address history. Check its relevance to the object.
Size/share/age strengthen or weaken contextual significance, but do not override sanctions or define a mathematical scale.

## Confidence and source quality

- HIGH: direct reproducible observations and reliable current attribution. Review the material alternatives.
- MEDIUM: evidence confirms the primary trace. Some attribution or context remains uncertain or requires external documents.
- LOW: weak or conflicting attribution, an incomplete path or one unconfirmed signal.
- NOT_ASSESSABLE: no basis for assessment. Explain which data is missing.

For each finding: fact / probable / hypothesis. A source can reliably confirm that a complaint exists without confirming its truth.
Quote a provider label as "provider X attributes the address to Y" until sufficient independent attribution is available.
Do not average different provider scores. Preserve their original scale, timestamp, methodology and scope when needed to explain discrepancies.

## Application examples

| Situation | Conclusion |
|---|---|
| Documented purchase, reconciled CEX withdrawal, sufficient coverage, fresh checks | LOW for the receipt; overall address history may remain UNKNOWN |
| Confirmed hack anchor → transit address → investigated receipt, amounts/time reconciled | HIGH; confidence depends on attribution quality and continuity |
| Address absent from the OFAC list, no other data | UNKNOWN overall AML risk; no_match only in the specified list |
| Ransomware → ordinary CEX → client, no internal records | Client SoF UNKNOWN; a link to ransomware is not proven |
| Mixer used, economic context available, no specific criminal source established | MEDIUM may be possible with explanation; not automatically HIGH |
| Exact address and network in a dated official OFAC snapshot | HIGH address risk. Review current legal applicability separately. |
| Unsolicited dust from a designated address | Sanctions alert and applicability review; not proof of criminal control by the recipient |

## Reviewed finding fields

Use one category: `sanctions`, `fraud`, `stolen_funds`, `mixers`, `high_risk_services`, `patterns` or `unknown_sources`.

Set `assessment` only for a finding that concerns that assessment. Record the exact object and network in `claim`.
Set `corroborated` only if evidence supports the claim. Record `material` only after review of the effect on the subject.
Use `transaction_ids` to identify the relevant transfer events. For confirmed continuity, include the trace evidence and method.

Record `unresolved_boundary` if a service or another gap interrupts the trace. One provider label does not establish HIGH.

## Practical decision

Phrase recommendations as investigate / request documents / escalate / monitor / decision pending.
Approval, account restrictions and SAR/STR depend on authority, local law and organizational policy.

For LOW, suggest proportionate monitoring. For MEDIUM, targeted checks. For UNKNOWN, the missing information.
For HIGH/CRITICAL, EDD, evidence preservation and timely escalation. Prevent tipping-off where applicable.
