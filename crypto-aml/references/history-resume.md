# Merge saved history and resumed deltas

Use this procedure when an investigation needs observations from several original collection directories, especially an Etherscan run followed by resumed runs.

## Preserve and merge

1. Keep every original directory, including `source.json`, `result.json`, raw response files, and `resume.json` when present. A resumed collector output contains newly fetched pages only. A cumulative cursor does not contain the earlier evidence.
2. Pass the original directories to the merger. Do not pass rendered reports or edited assessment JSON files.

   ```bash
   python scripts/merge_collections.py \
     --collection /cases/history-first \
     --collection /cases/history-resumed \
     --output /cases/merged-investigation.json \
     --language en
   ```

3. Read `collection_coverage`, its per-range streams, and `limitations`. Treat missing pages as unavailable evidence, even when a resumed run says `exhausted_for_source`.
4. Review the merged observations before assessment or screening. The merger resets assessments to unassessed and sanctions to UNKNOWN. It does not merge screening, attribution, findings, or Source of Funds conclusions.
5. Keep the original directories accessible. Evidence locators and source artifact URIs refer to their absolute locations. Moving the JSON alone does not create a portable evidence bundle.

The output path must not exist. `--language` is required and records the resolved report language. Generated content remains English (`content_language: en`); use the normal localization workflow before presenting another language.

## Verification and deduplication

The merger calls `prepare_report.prepare`, which uses the existing normalizer to verify saved artifacts before interpretation. It does not modify those APIs or the input files. Their path, symlink, SHA-256, size, and byte-count checks remain authoritative. A normalization-error limitation causes the merge to fail rather than hide conflicting or malformed observations.

Source and evidence IDs receive a per-input prefix. Original source URLs, hashes, retrieval dates, and evidence locators remain available. Identical canonical transfer IDs merge only when their normalized substantive fields agree. All contributing evidence references remain attached. Different values for one transfer cause rejection. Collections with different subjects, networks, or commands also cause rejection.

Indexed ERC20 and TRC20 rows do not necessarily have canonical event indexes. The merger deduplicates the same saved page and row position, not rows that merely share transaction, asset, sender, recipient, and amount. Two identical rows in one page remain two observations. For indexed EVM pages, page identity includes query scope, stream, page number, and canonical row-list hash. For other indexed token responses, identity uses the saved artifact hash. If the same token transaction/asset appears in different page identities, the merge fails because the observations could overlap. Obtain canonical event evidence or resolve the overlapping collection inputs. The merger does not invent log indexes or silently add ambiguous token totals.

## Resume proof and coverage

For successful indexed sources, the merger compares indexer metadata with the saved URL query parameters, including address, chain ID, frozen block range, page size, sort order, stream action, and page number. It checks the page envelope and rows within that scope.

The collector checkpoint hashes the row list as:

```python
hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()
```

This is distinct from the SHA-256 of the raw response artifact. The merger checks both through the appropriate layers. It compares saved row-list hashes with cumulative `resume.json` page hashes. Checkpoints for the same scope must form consistent prefixes. Conflicting checkpoints, divergent page contents, and saved pages beyond a declared exhaustion boundary cause rejection.

A stream gets `exhausted_for_source` only when a checkpoint claims exhaustion, every cumulative page is available and hash-matched, earlier pages are full, and the final saved page is shorter than the declared page size. Missing original pages, missing checkpoints, or insufficient proof keep overall coverage partial. Input order does not determine cursor order.

Even verified exhaustion is limited to the declared provider endpoint and block range. The output always has `collection_coverage.complete: false`. It does not certify lifetime history, chain finality, provider accuracy, receipt execution, sanctions clearance, ownership, or economic provenance. Checkpoints and source logs are unauthenticated local metadata; hashes detect inconsistency with saved files, not a maliciously rewritten collection.

## Remaining limits

- Non-indexer collections retain their original coverage metadata and merge conservatively as partial; their cursor protocols are not reconstructed.
- Separate ranges remain separate coverage groups. The merger does not prove that those ranges cover an entire chain history.
- Indexer exhaustion does not bypass provider record caps or unsupported event types. Preserve collector limitations and use narrower collection ranges where necessary.
- Sources retain their individual status. Per-source `history.reached_end` is unset in the union because a single resumed directory cannot prove earlier page availability.
- No transfer is created from checkpoint hashes, counters, or aggregate balances. Missing event evidence remains missing.
- Flows are observed edges with unknown fund continuity. BTC input/output allocation, internal-call economic funding, customer attribution, and token authenticity require separate review.
