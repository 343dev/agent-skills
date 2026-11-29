# Crypto AML

Crypto AML investigates public cryptocurrency addresses, transactions, and the source of funds. It compares addresses with the OFAC SDN list. It produces an offline HTML report with evidence, a transaction graph, and coverage limits. It does not certify legality or exchange acceptance.

For verified coverage and limits, see [release readiness](references/release-readiness.md).

## Install

1. Copy `crypto-aml/` into your skills directory.
2. Keep `SKILL.md`, `requirements.txt`, `scripts/`, `references/`, and `assets/` together.
3. From the copied directory, install the dependencies with Python 3.10 or later:

   ```bash
   python -m pip install -r requirements.txt
   ```

For CLI export to PDF, install Playwright and Chromium:

```bash
python -m pip install playwright
python -m playwright install chromium
```

## Use the skill

Specify a public address or transaction ID (TXID). Give the network if you know it. An EVM address or a 64-character TXID alone does not identify a network. You can request Deep mode. English is the only included report locale. Other report languages require a separate translation catalog.

Example: "Investigate the source of funds for TXID on Ethereum. Use Deep mode. Produce a report in English."

Never submit private keys, seed phrases, or signatures for screening. Share reports only with authorized recipients.

## Direct CLI

Use a new case directory for each investigation. Run the commands from the skill directory:

```bash
python scripts/investigate.py --language en --network bitcoin \
  --address 1A1zP1eP5QGefi2DMPTfTL5SLmv7DivfNa --max-pages 1 \
  --out cases/bitcoin-check
python scripts/review.py validate cases/bitcoin-check/investigation.json
python scripts/publish.py --input cases/bitcoin-check/investigation.json \
  --base-dir cases/bitcoin-check --out cases/bitcoin-package
```

The package contains HTML, referenced raw evidence, investigation JSON, validation results, and a SHA-256 manifest. Hashes detect byte changes. They do not authenticate a remote source.

Open `report.html` in a browser. The report does not require a server or external visualization service. For PDF output, use the HTML print menu or add `--pdf` to `publish.py` if Playwright and Chromium are available.

For an exact receipt, use `--txid TXID --purpose source-of-funds`. Specify `--event-locator` if necessary. For a Bitcoin output, use a locator such as `vout/0`. Add `--package` to `investigate.py` to publish after validation. See [document review](references/document-review.md) for local records.

If the CLI returns code 3 for a non-English report, complete the translation task before publication. See [localization](references/localization-analytics.md). To use saved HTTP responses, see [replay](references/replay.md).

## Coverage

- Bitcoin: Esplora history and exact UTXO observations.
- Ethereum, Polygon, Arbitrum, Optimism, and Base: public RPC transaction reads. Historical address collection requires `ETHERSCAN_API_KEY` for Etherscan V2.
- TRON: native and indexed TRC-20 history within provider limits.
- XRP Ledger: validated payments, delivered amounts, and bounded account history.
- OFAC: exact SDN identifiers for observed addresses. The automatic screening does not cover EU or UK sanctions.
- GoPlus: bounded checks for supported EVM targets. Provider labels are claims, not independent evidence.
- THORChain: bounded protocol discovery and selected native endpoint checks. See [release readiness](references/release-readiness.md) for route limits.

A missing result does not show low risk. On-chain observations alone do not establish economic origin or ownership.
