# Standalone visual report

Before populating a report, read [localization and analytics](localization-analytics.md) for language resolution, required presentation fields, chart semantics and summary/full printing. Read [attribution](attribution.md) when adding provider labels.

## HTML report procedure

Use the existing workflow/risk/exposure methodology. Additional sequence for HTML:

1. Collect permitted public data with `collect.py`. Clarify the network for an ambiguous EVM address. Check history completeness and finality separately.
2. Create a normalized evidence report: `prepare_report.py --collection CASE_DIR --language LANGUAGE --output investigation.json`. Raw artifacts are verified by SHA-256 and allowed only within CASE_DIR; executed transfers automatically populate the graph/timeline. Unknown token precision remains null and is displayed in raw units. Single-command execution: `investigate.py --language LANGUAGE --network NETWORK --address ADDRESS --out NEW_CASE_DIR`; it also performs OFAC exact screening and policy analysis. Missing economic documents do not become LOW.
3. Investigate raw artifacts, attribution and sanctions. Check automatically normalized observations, history completeness and source availability. Supplement only with confirmed observations. Add findings, evidence, limitations, recommendations and separate assessments. Follow the contract below.
4. Run `review.py validate investigation.json`. Fix all errors. The validator checks consistency, not truth, list freshness or adequacy of analytical judgment.
5. Run `render_report.py --input investigation.json --output report.html`. The renderer revalidates the data itself. Use a new file for a new run: existing files are not overwritten.
6. Open the HTML in a browser. Check the conclusion, graph, filters, evidence and print preview. Give the user absolute paths to HTML and JSON and state material limitations.

When sources are unavailable, produce an honest UNKNOWN report with empty states. Do not populate the graph with invented transfers for appearance.

## CLI

From the Skill directory:

```bash
python scripts/collect.py btc-address --address 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa --max-pages 1 --out /tmp/btc-case
python scripts/prepare_report.py --collection /tmp/btc-case --language en --output /tmp/investigation.json
# Now the agent/analyst investigates evidence and supplements JSON, not the renderer.
python scripts/review.py validate /tmp/investigation.json
python scripts/render_report.py --input /tmp/investigation.json --output /tmp/report.html
```

Opening `report.html` requires no server, npm, Python or internet. For PDF, click “Save PDF / print”, choose A4 and disable browser headers/footers if necessary. Choose summary for overview/limitations or full for the graph, legend, all events, sources and evidence. For large datasets, the graph initially shows 160 links with a show-more control; the complete event log below is preserved. The current graph filter is printed, not an invented aggregate origin.

## JSON extension contract v1

Version 1 reports without a graph are valid. The HTML report shows when graph data is missing. The JSON record is the source of the report data.

- `subject`: address or TXID for the first screen; `network`: exact network; `demo`: true only for synthetic data.
- `nodes`: array of `{id, label?, kind?, risk?}`. Plain addresses can be identified by ID. Labels cex/bridge/service/contract and HIGH/CRITICAL require `source_id` and `evidence_ids`: the renderer does not perform attribution itself.
- `transactions`: array of transfer observations `{id, txid, from, to, chain, asset, amount_raw, decimals, time, source_id, evidence_ids, confirmed, explorer_url?}`. from/to are existing node IDs. For UTXO, from/to connect an address to a kind=transaction node: edge_semantics=utxo_input/utxo_output. Do not create a Cartesian product of inputs/outputs as proven value allocation between owners. For tokens, use a specific log/event; multiple transfers of one TXID have different IDs. For XRPL, use only the actually delivered amount of a successful validated Payment.
- `asset`: canonical identifier (`native:ETH`, `erc20:0x...`, `trc20:T...`, `xrpl:USD:ISSUER`), not just a ticker; `symbol` is an optional untrusted display value. raw is a nonnegative integer string; decimals is 0..36 or null. With null, the UI shows only raw units, without a decimal amount. Unknown decimals are not replaced with 0/6/18.
- `flows`: array of `{id, transaction_id, from, to, chain, asset, amount_raw, decimals, time, source_id, evidence_ids, relation, confirmed, service_boundary?, fund_continuity?, boundary_evidence_ids?, explorer_url?}`. Transfer fields match transactions. relation: onchain/indirect/hypothesis/unknown. Every line rests on an observed transaction; presumed attribution does not create a nonexistent transfer. For non-transfer relationships, use findings/exposures, not a quantitative line.
- `service_boundary`: for example cex/bridge/mixer. This is a provenance boundary, not a denial of an actually observed transfer. Even with mapping documents, the graph marks the boundary conservatively. Do not disclose internal exchange records in public HTML.
- `findings`: existing contract plus `severity` (info/MEDIUM/HIGH/CRITICAL), `assessment` (address_assessment/transaction_assessment), `meaning` — human-readable explanation, `category` — sanctions/fraud/stolen_funds/mixers/high_risk_services/patterns/unknown_sources. Substantiated HIGH/CRITICAL requires a factual finding; LOW is incompatible with unresolved material factors in the same scope. State alternatives; do not mark a hypothesis established=true.
- `source_of_funds.explanation`: human-readable explanation; `sof_documents`: list of required documents.
- `sanctions`: regimes, dataset/check date, screening evidence with source. `counterparty_identifier_match` means a match in the observed dataset, not designation of the subject itself. A TXID is not an address for screening. LOW is blocked when local snapshot freshness is unverified or list_as_of is more than 7 days before reported_at (conservative policy, not a legal rule). Do not turn an exact match into a legal accusation or a no-match into LOW.

Times are ISO8601 with timezone. Sorting uses event dates; raw amounts are processed with Decimal, not float. Do not sum different assets or repeated movements of the same amount. Shares, Sankey and percentages are not displayed: the current contract contains no proven funds allocation.

## Analytical policy

`analyze.analyze(report)` applies qualitative policy only to reviewer findings with an explicit `assessment`. Material HIGH requires `epistemic=fact`, `corroborated=true`, `material=true`, `fund_continuity=confirmed`, with no unresolved_boundary. CRITICAL for exact designation of the object itself additionally requires subject_identifier_match and network_applicability_reviewed with sanctions evidence. These fields are reviewable analyst judgments, not proof of truth in themselves. LOW requires all gates, documents, substantiated SoF, a current no-match and no unresolved risk findings. Dust/omnibus links do not automatically increase risk for the entire wallet.

## Design and security

Cytoscape.js 3.33.1 (MIT) and Apache ECharts (Apache-2.0) are embedded in the HTML; license in assets/vendor/CYTOSCAPE-LICENSE. No external fonts, CDN, analytics or fetch. CSP blocks network connections; scripts are allowed only by SHA-256. Untrusted strings are HTML-escaped, JSON strings escape `<`, details are inserted using textContent. Links are HTTPS only, without userinfo, with noreferrer. Common secret fields and credential-bearing URLs are rejected; this is not a universal secret detector: manually review the data before sharing the file. Never include seed/private keys/API headers, KYC or personal statements. HTML contains financial information: share only with the owner's consent.

Current limitations: no automatic owner attribution, full multi-hop search, arbitrary ABI decoding or non-transfer internal trace decoding or quantitative taint. Standard ERC20/TRC20 Transfer events, native transfers, BTC UTXO edges and XRPL delivered payments are normalized automatically. The graph limits detail but does not hide the full event log. Dates/amounts and explanations must come from analysis, not the renderer. The conservative CLI draws only supported executed observations; unsupported/incomplete data remains in evidence with explicit limitations. The analyze.py policy works with relevant reviewer findings rather than inferring risk from the graph alone.
