# Utilities and error handling

Requirement: Python 3.10+; `python -m pip install -r requirements.txt` for jsonschema. Collectors use the standard library; validation uses a maintained JSON Schema library. Run from the Skill directory or use absolute paths to scripts/.
The utilities use no private keys, wallet connections, write-RPC, transactions or payments.

## investigate.py — complete preliminary report

`python scripts/investigate.py --language en --network tron --address PUBLIC_ADDRESS --out NEW_CASE_DIR`

For a TXID, use --txid; specify the EVM network explicitly. Outputs are collection/raw artifacts, normalized investigation.json and report.html. By default, one OFAC snapshot screens observed addresses; --skip-sanctions leaves UNKNOWN, --ofac-xml uses a local snapshot with unverified freshness. A TXID is not compared with an address list. Counterparty matches do not designate the recipient as sanctioned. Every run uses a new directory.

For a history collection that resumes from saved pages, see [history resume](history-resume.md).

## collect.py — evidence collection, not an AML verdict

Example for one BTC mainnet TXID:

~~~bash
python scripts/collect.py btc-tx --txid PUBLIC_TXID --out /path/to/new-case/btc
~~~

Example exact identifier lookup against a fresh OFAC snapshot:

~~~bash
python scripts/collect.py ofac --address PUBLIC_ADDRESS --chain bitcoin-mainnet --out /path/to/new-case/ofac
~~~

For subsequent addresses, use the already downloaded snapshot rather than downloading the list again:

~~~bash
python scripts/collect.py ofac --address PUBLIC_ADDRESS --chain tron-mainnet --xml /path/to/new-case/ofac/raw.xml --out /path/to/new-case/ofac-second
~~~

Each command creates a **new** directory: raw.xml/raw.json, source.json and result.json. An existing directory is not overwritten.
Exit 0 means successful collection/parsing, not low AML risk. Exit 2 means error/unavailability. A nonempty transport response is preserved even on a parse error.
The source record contains UTC retrieval time, final URL, SHA-256, bytes, attempts, HTTP status and available Last-Modified.
Local file read time is not network retrieval time. Preserve the original source.json; check Publish_Date and recent actions.

OFAC lookup compares address identifiers across all currency annotations. EVM hex is case-normalized; Base58 remains case-sensitive.
Bech32 uniform case is normalized, but checksum is not verified. Validate the address using the network procedure before screening.
--chain is declared context, not a list filter or proof of matching network control. Manually check annotation/network.
An identifier_match result requires checking the primary record and legal applicability. No-match applies only to this SDN snapshot.
The aml_risk output is always UNKNOWN: the collector lacks data for a full investigation.

The btc-tx command retrieves exactly one transaction. btc-address retrieves limited confirmed history with paging. Neither clusters addresses nor determines SoF. For other commands and limitations, see [collection-sources](collection-sources.md); for the visual workflow, see [visual-report](visual-report.md).
Outputs are satoshi strings with decimals=8. Inputs and the raw response are preserved for checking outpoints.

## Network contract

- GET and read-only POST/RPC only to fixed documented endpoints. Timeout 25 seconds per attempt, at most 3 attempts.
- Retry for 429/500/502/503/504 and transport failures. Exponential backoff with jitter when Retry-After is absent.
- Retry-After supports seconds and HTTP date. If the wait exceeds 30 seconds, the command stops rather than retrying before permitted.
- 401/403 and other permanent HTTP errors are not retried automatically. Check permissions/key/plan manually.
- Maximum body 64 MiB; exceeding it is a failure, not a partial list with no-match.
- XML DTD/entities are rejected; standard SDN root, publication date and digital IDs are required. Enhanced/advanced formats are unsupported.
- An HTML block page, incorrect TXID, malformed JSON/XML and application errors do not become empty successful results.
- There is no automatic fallback to unknown APIs. The agent chooses and documents a permitted alternative.

Follow the same principle for all external tools/APIs: transport success ≠ usable data. Preserve paging checkpoints, scope and errors.
Send credentials only in the designated header from the environment; not in public URLs, logs, reports or the repository.

## review.py — local analysis checks

~~~bash
python scripts/review.py validate /path/to/report.json
python scripts/review.py path /path/to/transfer-path.json
python scripts/review.py xrp-payment /path/to/xrp-payment.json
~~~

validate: exit 0 when structural/decision gates pass, 1 on violation, 2 on read/JSON error.
Checks evidence links, rejects evidence from unavailable sources, checks gates for LOW and support for crossing a service boundary.
This is not a replacement for human review: the agent may incorrectly set gates=true or cite weak evidence.
path: checks declared edges, chronological order and service boundaries. Even observed_edges_only does not prove specific coin provenance or common ownership.
Cross-chain/swap and all pooled services require separate analysis. Not intended to resolve exact event ordering within a single timestamp.
xrp-payment: obtains delivered_amount from a successful validated Payment; unavailable/missing/failed → null. Amount/DeliverMax is not used as fallback.
