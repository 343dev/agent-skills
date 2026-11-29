# Replay saved HTTP responses

Use `investigate.py --replay MANIFEST` to run a case without live HTTP requests. A missing response stays unavailable. It does not show a negative result.

The manifest contains a `responses` array. Each row has these fields:

- `url`: Original HTTPS request URL, with secrets removed.
- `retrieved_at`: Original acquisition time, with UTC offset.
- `http_status`: `200` for a saved success response.
- `artifact`: Local file path relative to the manifest directory.
- `bytes`: Original byte count.
- `sha256`: Full SHA-256 digest of the response bytes.
- `method`: `GET` by default. Set `POST` for a saved JSON-RPC response.
- `body_sha256`: SHA-256 of the original HTTP request body for `POST`.

Replay requires the original response bytes. Do not change line endings, encoding, acquisition dates or digests. Replay matches the URL, method and body digest. Query order does not change the match.

Midgard pages without a subject filter can contain a route. Discovery examines saved pages within the request budget. It retains only rows with an exact address or transaction reference in the case. It records the original page URL. Such pages do not prove complete history or a successful subject-specific lookup.

If you have the saved XRP-to-BTC route, extract it into a separate directory. Run this command from the skill directory:

```bash
python scripts/investigate.py --replay /path/to/crypto-aml/tests/artifacts-v20/xrp-btc-replay.json \
  --network xrpl --txid B02510FE4EFFA36629C6119855D6B6428562C76F6969DAC623254C35422158FD \
  --language en --package --out cases/xrp-to-btc
```

Run `python scripts/evidence_package.py cases/xrp-to-btc/evidence-package` after publication. Other saved requests, such as THORNode status, are necessary for independent state reconciliation. A confirmed BTC outpoint does not establish the economic source of the XRP.
