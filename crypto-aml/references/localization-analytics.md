# Localization and analytics

## Language selection

For agent-led work, use English unless the user specifies a report language. For direct CLI use, pass `--language` or supply a language in the report metadata. Use a BCP 47 tag, such as `en` or `es-MX`.

The renderer does not generate translations. English (`en`) is the only included UI catalog. For other languages, supply a complete `presentation.ui` catalog. The locale must also support date and number formatting in Babel. The renderer rejects empty or missing UI entries. It does not assess translation quality.

## Prepare a translation task

Use the standalone CLI to create a task from a source report. The task lists every UI key and each required narrative string that lacks a translation. It leaves translations blank; no fake translation is generated.

```sh
python scripts/localize_report.py export \
  --input investigation.json --language es-MX
```

The command creates a unique task file beside the input file. It prints the absolute path of the task file. If you specify `--output`, the path must not exist.

Complete the values in `ui` and `text`. Keep task keys and source values unchanged. Set `TASK_PATH` to the path that the export command prints. Apply the completed task to the same source report:

```sh
python scripts/localize_report.py apply \
  --input investigation.json --task "$TASK_PATH" \
  --output investigation-es-MX.json
```

The apply command rejects missing or blank catalog values. It writes `presentation: {language, ui, text}` and does not change evidence IDs, evidence values, addresses, amounts, classifications, or stored narrative. A translation of narrative evidence observations is a presentation-only view. Preserve original evidence in the report data. Review translated observations for factual equivalence.

For a renderer locale override, provide a matching presentation catalog. A stale catalog for a different locale is rejected with the complete required UI and narrative list, not an incomplete first-error message. Missing text errors identify each field path and source sentence. The `missing_localizations(report, language)` API returns structured entries with `kind`, `key` or `path`, and `source` fields.

The renderer escapes catalog text. Translation text does not alter identifiers, amounts, risk levels, certainty or evidence references. Do not translate facts by changing those values. Never use a translated observation as a replacement for its stored evidence.

For automatic CLI collection, use `prepare_report.py` with `--language`, then prepare presentation strings and render. Automatic narratives use `content_language: en`; a different output locale requires translations. `investigate.py` accepts `--presentation FILE` for a complete agent-authored presentation packet. For agent-led investigations, author the narrative in the resolved language and set `content_language` to that language.

Native HTML date inputs use browser locale. Babel formats report amounts and timestamps; browser Intl formats chart labels. Currency identifiers and asset units remain unchanged. No machine-translation service is required.

## Visual semantics

Overview includes assessment/confidence, evidence-backed findings, source coverage, activity, per-asset volume, a short observed-transfer map, risk categories, limitations and recommendations. Investigation details disclose the full graph, timeline with full transaction hashes, evidence, source details and methodology.

- Activity counts transfer events, not unique transaction hashes. Multiple logs or UTXO sides may belong to one transaction.
- Volume is available only when the checked subject node is identified. Set `subject_node_id` when node IDs differ from the public subject address. Incoming and outgoing events are grouped by asset/date; self transfers and fees are excluded. No fiat conversion is inferred.
- Unknown decimals, inconsistent precision, unsupported coordinates or BTC UTXO observations suppress volume analytics. Exact values remain in the event log. No heuristic change-output attribution is used.
- Date/asset filters affect analytics and timeline. Graph has separate asset/date/relationship filters. Progressive disclosure shows 160 edges at first, then more on request. All transactions remain in JSON and the detailed timeline.
- No Sankey, taint share or origin percentage is computed. CEX/bridge/service nodes mark interruptions in provenance. Observed neighboring transfers do not prove specific fund continuity.
- Category status is unknown unless findings exist or `category_checks` explicitly documents a negative check with valid `evidence_ids`. Silence does not mean not detected.
- End of history means the available endpoint was exhausted within its specified range, not complete knowledge of ownership or source of funds. Do not infer coverage percentages.

## Print

The print selector provides summary and full layouts with localized text and A4 styles. Summary retains the verdict, findings, coverage, charts, short observed-transfer map, limitations and recommendations. Full adds all detailed records. The graph becomes a static image of the currently disclosed/filtered graph; the complete transaction log is preserved in full print. Print graph captions state the number shown. Charts render as SVG. Disable browser headers/footers when saving PDF. Very large histories may require many full-report pages; summary is intended for ordinary recipients.

Reports embed Cytoscape.js and Apache ECharts with license files under `assets/vendor`. No CDN, server, external fonts or network requests are needed to view reports. Browser automation asserts zero external requests.
