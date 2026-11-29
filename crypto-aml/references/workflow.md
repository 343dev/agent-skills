# Adaptive workflow

Basis: FATF F1 §§7–10, 18–20; F2 §§31–42, 229–278; OFAC O1; HMRC H1; TRM T1–T3.
Source identifiers are detailed in bibliography.md. The limits below are the Skill's engineering budget, not FATF requirements.

## 1. Identification — establish the object

Record case ID, UTC time, decision purpose, jurisdiction/user role, network and chain ID/mainnet, asset (contract or issuer+currency), address/TXID.
Specify the particular BTC vout, EVM/TRON log index or XRP payment and destination tag when assessing a receipt.
Check format and checksum using a standard SDK/explorer; do not guess a correction to an address. Multiple possible networks → clarification, not random selection.
Establish the [start,end] window, snapshot block/hash and finality. If no window is given, propose the last 90 days for an address; this is not “the entire history”.
For SoF, the window must include prior acquisition of the funds. A new address alone proves nothing.
**Done:** the object is unambiguous or the report explains why identification is impossible.

## 2. Data collection — obtain observations

Start with an explorer/RPC or documented API. For each attempt, record URL/method, parameters without secrets, retrieved_at, provider date/block, status, coverage and raw artifact/hash.
Distinguish ok, partial, unavailable, unsupported, not_queried and stale. HTTP 200 with error/null is not evidence of no activity.
Paginate within budget. Save the cursor, actual block range reviewed, page count and stopping reason.
Cross-check critical TXID/amount/status with an independent node/source if available. Two explorers on the same indexer are not necessarily independent.
Separate confirmed/validated from pending and failed. Filter spam, approvals and fake token events using network procedures, not the token name.
**Done:** an observation ledger with known coverage, not merely a page screenshot.

## 3. Sanctions screening — check lists and context

Choose applicable regimes (OFAC; UK/EU/UN and local lists where relevant). OFAC-only does not mean global sanctions clearance.
Check the object and relevant direct counterparties against fresh official data, then available extended provider coverage.
Preserve exact address, currency/network annotation, entity/list ID, program, list date, designation status and retrieval date.
Compare addresses exactly after network-specific normalization. Fuzzy matching applies to names, not addresses.
Distinguish: exact list identifier; provider-attributed ownership; direct transfer; indirect path; no_match_in_checked_dataset; UNKNOWN.
For EVM, a matching 20-byte address on another network is a potential link requiring verification of network and control, not automatically the same owner.
Compare the designation effective date with transaction time. A current entry does not prove that a historical transaction violated sanctions then in force.
Delisting does not erase history, but an old label does not prove a current prohibition. Check recent actions and licenses with compliance/legal.
The OFAC 50 Percent Rule concerns ownership of legal entities, not “50% dirty coins”. The public address list is incomplete.
For a confirmed current match: escalate urgently and preserve evidence; suggest pausing the decision within the scope of authority. Do not move funds.
**Done:** status of every checked object, a list of unchecked regimes and the limits of the conclusion.

## 4. Attribution — establish label reliability

Priority: official designation/court document for the specific claim; confirmed service record; analytics provider with an explainable methodology; OSINT; user complaint.
Reliability depends on the claim: blockchain proves a transfer, not the owner's identity documents; a criminal charge is not a conviction.
For each label, preserve category/entity, address, source, applicability date/period, corroboration, contradictions and confidence.
Copies of the same original complaint are not independent corroboration. Leave disputed attribution disputed.
High activity can suggest a service wallet but does not justify naming an exchange or owner.
**Done:** an attribution register with supporting grounds and unresolved conflicts.

## 5–6. Trace and exposure — follow relevant flows

Use chains.md and exposure.md. For SoF, work backward from a specific receipt; for an incident, forward from a proven anchor.
Check chronological order at every edge, amounts and the specific asset. Funding gas is not funding the token transfer.
Initial budget: 50 network requests, 200 unique transfers, 30 minutes; investigate direct counterparties first and up to 3 consecutive edges.
Three edges are a checkpoint, not a risk boundary. A strong relevant chain → propose expanding the budget and continue only with an explicit explanation.
Priority: critical sanctions fact, confirmed incident anchor, material unexplained inflow, then other branches.
Track visited items by chain+TXID+event/output to avoid recounting loops and self-transfers.
**Done:** every material branch has either been checked or listed as unchecked with a reason.

### Branch stopping conditions

- CEX/custodial pool without client records → service boundary; the service itself can be investigated, but other clients' deposits cannot be attributed to the client.
- Mixer/CoinJoin/unconfirmed bridge mapping → uncertainty boundary, not “clean origin”.
- Proven acquisition with consistent documents → SoF anchor reached; assess economic origin rather than searching endlessly for genesis.
- Unsupported network, pruned history, rate quota, ambiguous attribution → limitation; request data/an alternative.
- Budget reached or further investigation of a branch does not affect the question → stop with the extent of unreviewed data, not an automatic LOW.
- Urgent serious fact → escalate immediately without waiting for the entire graph; preserve a reasonable evidence set.

## 7. Red flags — analyze context

For each indicator, record the observation, hypothesis, alternative, check and result.

| Group | Observation requiring context | Next step / innocent explanation |
|---|---|---|
| Size/frequency | Structuring, repeated receipts, rapid sweep | Check business profile; batching, payroll and merchant settlement can look similar |
| Layering | Rapid split/merge, peel chains, many swaps/bridges | Check continuity and purpose; treasury management/arbitrage can be legitimate |
| Source | Proven hack/scam/ransomware anchor | Verify incident TXID, time, amount and link to the receipt |
| Anonymization | Mixer, privacy conversion, CoinJoin | Establish actual operation and context; privacy does not mean crime |
| Profile | Income mismatch, contradictory SoF, forged document | Request minimal supporting evidence; do not invent KYC/IP data from blockchain |
| Geography | Proven link to a prohibited jurisdiction/non-compliant VASP | Check current law/register; an address does not encode nationality |
| Stablecoins | Unexplained issuer/chain switches, OTC off-ramp, wrapped representations | Check economic reason, issuer, bridge linkage and control authority |
| Fraud | Repeated victim payments, phishing, unsolicited dust/poisoning | Check independent reports and genuine transfers; the recipient may be a victim |

FATF indicators are not a guilt checklist. Age, a privacy wallet or a region alone is insufficient.

## 8. Source of Funds — substantiate the economic history

SoF is the origin of specific funds; SoW is the activity that created total wealth. The source of the last transfer is not SoF.
Reconcile the explanation, size, dates, currencies, fees, account owner and on-chain receipt.

| Explanation | Useful documents requested in proportion to risk |
|---|---|
| CEX purchase | Account statement, trades/deposits/withdrawals history with TXID, link between account and client, fiat payment/bank statement |
| Employment/services | Contract, invoice/payroll, proof of performance and payment, payer details |
| Mining/staking | Pool/payout records, reward TXID, period and volume, expenses/activity history |
| Sale/investments | Acquisition and sale documents, exchange ledger, calculation of proceeds and movements |
| Gift/inheritance | Gift agreement/inheritance documents, relationship between parties and, for elevated risk, donor's source |
| DeFi yield | Initial capital, deposits/LP positions/rewards/swaps, contract and reconciliation |

A screenshot without a verifiable export is insufficient for a strong conclusion. Check lawfully provided documents for consistency; do not promise to establish authenticity without independent corroboration.
SoF statuses: substantiated / partially_substantiated / unsubstantiated / not_assessed.
Clarify which personal fields can be redacted while preserving dates, amounts and the account link. Do not store unnecessary PII in a public repository.

## 9–10. Assessment and reporting

Apply risk.md separately to the address and receipt. Prepare report.md.
Before delivery, check evidence IDs, denomination/decimals, double counting, sanctions freshness, CEX boundaries and UNKNOWN where data is missing.
Specify recheck triggers: new designation/attribution, transaction finalization, new documents or material movement of funds.
