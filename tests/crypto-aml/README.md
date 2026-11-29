# Crypto AML tests

Run these commands from the repository root:

```bash
python -m pip install -r crypto-aml/requirements.txt
python -m unittest discover -s tests/crypto-aml -v
```

The tests use synthetic fixtures and saved responses. They do not use live APIs. A successful test does not show that a provider is available.

## Optional replay test

If you have the version 2.0 evidence archive, extract it outside the skill directory. Set `CRYPTO_AML_REPLAY_MANIFEST` to the path of the extracted manifest:

```bash
CRYPTO_AML_REPLAY_MANIFEST=/path/to/crypto-aml/tests/artifacts-v20/xrp-btc-replay.json \
  python -m unittest discover -s tests/crypto-aml -v
```

Keep the response files in their original locations relative to the manifest. The replay test skips if the variable is not set.
