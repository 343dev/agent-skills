# Methodology sources and freshness log

Research date: 2026-10-23 UTC. All eight specified URLs were accessible through 9router extraction.
Direct HTTP to FATF returned 403; this is an access limitation, not an absent document.
The methodology below is an independent synthesis, not a translation of full copyrighted publications.
Runtime does not depend on the research workspace and does not require rereading the originals.

## Core documents: full text representations read

| ID | Primary document / verified URL | Date, completeness and application |
|---|---|---|
| F1 | [FATF Virtual Assets Red Flag Indicators](https://www.fatf-gafi.org/en/publications/Methodsandtrends/Virtual-assets-red-flag-indicators.html), [PDF](https://www.fatf-gafi.org/content/dam/fatf-gafi/reports/Virtual-Assets-Red-Flag-Indicators.pdf) | September 2020, full extracted text including cases and references. §§7–10: context and no automatic guilt; §§11–16: six indicator groups; §§18–20: not a supervisory checklist |
| F2 | [FATF Updated RBA Guidance](https://www.fatf-gafi.org/en/publications/Fatfrecommendations/Guidance-rba-virtual-assets-2021.html), [PDF](https://www.fatf-gafi.org/content/dam/fatf-gafi/guidance/Updated-Guidance-VA-VASP.pdf) | October 2021. Full text of 111 PDF pages read from the [official MENAFATF mirror](https://www.menafatf.org/sites/default/files/Newsletter/Updated-Guidance-VA-VASP.pdf). §§31–42 risks/P2P, §§148–163 CDD/EDD, §§175–204 travel rule, §§229–278 RBA/monitoring, §§300–304 reporting. Does not reflect subsequent revisions |
| O1 | [OFAC Sanctions Compliance Guidance for the Virtual Currency Industry](https://ofac.treasury.gov/system/files/126/virtual_currency_guidance_brochure.pdf) | October 2021, full text, from contents through resources/disclaimer. pp.4–8 lists/50 percent/reporting; pp.10–19 controls, lookback, screening, testing. Historical jurisdictions and deadlines are not copied as current |
| H1 | [HMRC AMLG11630 Source of Funds & Source of Wealth](https://www.gov.uk/hmrc-internal-manuals/anti-money-laundering-guidance-for-supervised-businesses/amlg11630) | Full current page text. SoF is the economic provenance of a specific transaction, not merely the sender's bank/exchange. SoW is the aggregate activity that created wealth. Revision date not established in extraction |
| T1 | [TRM Wallet Screening Best Practices](https://www.trmlabs.com/resources/blog/wallet-screening-best-practices-for-compliance-teams) | 2026-06-25, full text. Screening vs monitoring, KYC, audit trail, rescreening, false positives. Marketing claims are not used as legal rules or a guarantee of free API coverage |
| T2 | [TRM Fundamentals of Cryptocurrency Transaction Tracing](https://www.trmlabs.com/resources/blog/the-fundamentals-of-cryptocurrency-transaction-tracing) | Published 2025-11-26, updated 2026-05-05; full text. Anchor→flows→attribution→assessment→report. Explicitly requires exchange internal records for omnibus account attribution |
| T3 | [TRM Evaluating Indirect Risk](https://www.trmlabs.com/resources/blog/key-considerations-for-evaluating-indirect-risk-on-the-blockchain) | Page shows May 19 2024, structured metadata May 20; modified 2026-05-22. Full text. Hops are insufficient; service boundaries, time, intermediaries, chain-specific clues |
| C1 | [Chainalysis Wallet Screening](https://www.chainalysis.com/glossary/wallet-screening/) | Full current glossary, publication date not established. Distinction between address screening/KYT, attribution, audit/monitoring. The Skill does not adopt its numerical model or marketing coverage |

## Material additions

- **F3 — [FATF Stablecoins and Unhosted Wallets](https://www.fatf-gafi.org/en/publications/Virtualassets/targeted-report-stablecoins-unhosted-wallets.html), 2026-03-03.** Full text of 42 PDF pages read from an available [PDF copy](https://www.dirittobancario.it/wp-content/uploads/2026/03/FATF-Targeted-report-on-stablecoins-and-unhosted-wallets.pdf); contents/title compared with the official page and [official PDF extraction](https://www.fatf-gafi.org/content/dam/fatf-gafi/publications/targeted-report-on-stablecoins-and-unhosted-wallets.pdf). This is not cryptographic verification of identity with the original. §§43–58: issuance/circulation/redemption, P2P, bridges/wrapped/off-chain boundaries. §§61–70: issuer controls and analytics limitations. Annex A: 40 contextual indicators, not universal thresholds.
- **F4 — [FATF revisions R.1](https://www.fatf-gafi.org/en/publications/Fatfrecommendations/update-standards-promote-financial-conclusion-feb-2025.html), 2025-02-25.** Full page. Proportionality, differentiated measures, simplified controls for substantiated lower risk; not blanket de-risking.
- **F5 — [Seventh targeted update](https://www.fatf-gafi.org/en/publications/Fatfrecommendations/targeted-updated-virtualassets-vasps-2026.html), 2026-07-16.** Official summary page read in full. PDF extraction was truncated; full PDF review is not claimed. Only summary claims are used: implementation gaps, offshore VASPs, stablecoins, P2P, fraud.
- **F6 — [DeFi targeted report](https://www.fatf-gafi.org/en/publications/Virtualassets/targeted-report-decentralised-finance-2026.html), 2026-07-21.** Official summary page read in full, not the full PDF. Only the confirmed functional/RBA approach to actual control is used, without unverified recommendation details.
- **O2 — [OFAC recordkeeping final rule notice](https://ofac.treasury.gov/recent-actions/20250320), 2025-03-20.** Period changed from 5 to 10 years. O1 is therefore not a source for the current retention schedule. For a specific organization, check current 31 CFR 501.601, applicability start date and local privacy/retention rules.
- **O3 — [SLS namespace update](https://ofac.treasury.gov/recent-actions/20240507_44).** The parser is not tied to an obsolete XML namespace; standard schema is checked structurally.
- **A1 — [Agent Skills specification](https://agentskills.io/specification).** Current page read in full. name/description, optional compatibility/metadata, progressive disclosure, relative references; harness-specific extensions are not required.

## Technical sources

Documented read methods and access terms are listed directly in chains.md and sources.md.
Read: Esplora API; relevant EVM JSON-RPC sections; TRON receipt/TRC20 paging/rate limits; XRPL partial payments, account_tx and public server restrictions.
Coverage, limits and licenses are kept in sources.md to avoid duplicating rapidly changing information.

## Skill policy, not regulatory quotations

LOW/MEDIUM/HIGH/CRITICAL/UNKNOWN categories, confidence levels, JSON format, the 50 calls/200 transfers/30 min budget and 3-edge checkpoint are local operational rules.
FATF/OFAC do not prescribe universal risk scores, acceptable exposure percentages or “safe hops” for this Skill.

## Updating

When a requirement, source, list or API changes, recheck only the affected branch; record reviewed_at and the behavioral change.
Do not use research extracts as a current sanctions dataset. Obtain a new snapshot for each investigation and preserve its date.
PDF images/diagrams were not automatically reconstructed; full reading refers to text extractions.
