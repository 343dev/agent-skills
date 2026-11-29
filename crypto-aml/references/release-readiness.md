# Crypto AML v2.0 release review

**Decision: READY WITH DOCUMENTED LIMITATIONS.** The base release supports bounded public investigations. It does not replace professional AML data or establish economic provenance from chain history alone.

## Completion checklist

| Work | Initial defect or gap | Change and acceptance criterion | Result | Limit |
|---|---|---|---|---|
| Evidence integrity | Raw OFAC XML did not match the manifests. | Restore original bytes. Validate each package after extraction in a new directory. | Pass. See the integrity log in the evidence archive. | Hashes do not authenticate a remote server. |
| Risk assessment | An official finding could remain outside the address assessment. | Use an exact address and network record. Keep legal applicability, transaction risk and economic origin separate. | Pass for the live positive control and the cross-network fixture. | The automatic CLI does not substantiate professional adverse attribution. |
| Receipt research | Review stopped after 12 events. | Follow exact BTC outpoints within depth, request and time limits. Record why each branch stops. | Pass for the live Deep procedure. | Economic source remains unknown. Account history is not allocation proof. |
| Documents | No agent test covered both document formats. | Read CSV and PDF statements. Compare the ledger sequence and the receipt. | Both synthetic cases passed in the test agent. | No authenticated exchange ledger. A matching withdrawal does not prove economic origin. |
| Public intelligence | No live direct-counterparty agent report. | Use primary public records and the exact on-chain relationship. | The test agent completed the historical Bitcoin case with court records. The material finding produced HIGH address risk for this case. | One investigated counterparty. Search and public source access depend on the agent environment. |
| Protocol tracing | The accepted directions did not include a refund. | Compare protocol records with native transactions. | XRP to BTC, BTC to XRP streaming, and one BTC refund passed. | Neither ETH direction passed both native checks. Native checks do not prove finality or ownership. |
| Agent and CLI | The previous German session stopped before its final answer. | Publish offline HTML, PDFs, and evidence. Give a final answer in the selected language. | Russian document reviews and the German override case passed in the test agent. | Replay is not a new live investigation. |
| Visual QA | The Summary contained technical tables and cards. | Use a separate Summary projection. Inspect both PDFs and offline HTML. | The Summary excludes native cards, branch lists, and the evidence inventory. | The Full PDF retains the technical records. Use HTML to inspect dense graph edges. |

## API access

- [OFAC Sanctions List Service](https://sanctionslist.ofac.treas.gov/Home/SdnList) supplies official list downloads. The Skill uses standard SDN XML. It does not parse the advanced format or screen UK or EU regimes.
- [GoPlus Address Security](https://docs.gopluslabs.io/reference/addresscontractusingget_1) documents Bearer access. Use `GOPLUS_ACCESS_TOKEN` if necessary. The adapter uses the supported EVM networks. Its labels are provider claims.
- [TRM sanctions](https://docs.trmlabs.com/guides/sanctions/introduction) requires contact and onboarding for the free API. The public guide does not give its contract or quotas.
- [Chainabuse](https://docs.trmlabs.com/guides/chainabuse/getting-started) documents authentication. Its reports are allegations until separate evidence supports them. Current quotas and reuse rights remain unknown.
- [OpenSanctions](https://www.opensanctions.org/docs/commercial/exemption/) has use-specific terms. Do not assume free commercial access.
- [Arkham](https://arkm.com/llms/guides/getting-access.md) requires access approval and uses credits. The audit found no evidence of free unrestricted access.
- The [THORChain querying guide](https://dev.thorchain.org/concepts/querying-thorchain.html) describes Midgard and THORNode. The two Liquify endpoints returned live data for the XRP route. The audit has no result for an alternative host.

For the CLI procedures, see [replay](replay.md) and [document review](document-review.md).

## Native ETH limits

The BTC-to-ETH sample matched the BTC inbound. Its Ethereum transaction paid an outer router address. The native check does not identify the internal payee.

The ETH-to-BTC sample matched the BTC output. Its ETH inbound value had more precision than the protocol amount. The exact comparison did not match. Do not include these directions in live-verified coverage.
