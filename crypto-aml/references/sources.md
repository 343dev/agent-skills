# Sources and authorized access

Checked 2026-10-23. This is a documentation snapshot, not a promise of unchanged pricing or current lists.
Use official sources and read-only tools available to the agent first. At first use, check the terms for your scenario.
Public availability of a page ≠ permission for bulk scraping or commercial data use.

## Free core

| Source | Data and networks | API / registration / limits | Accuracy, automation and status |
|---|---|---|---|
| OFAC Sanctions List Service | Official designated entities, programs and some digital currency identifiers, including BTC/ETH/TRX/XRP where published; not a full blockchain index | Bulk XML/CSV without a key; public quota unpublished; download one snapshot per investigation, query locally | Official download interfaces are intended for data. Exact match does not cover all addresses, ownership rules or other regimes. Live download and parser verified |
| Blockstream Esplora | BTC mainnet transaction, UTXO, status, address history; separate testnet/Liquid hosts | Keyless REST; exact guaranteed free quota unpublished; small read-only calls, cache, backoff | On-chain facts, not AML labels. Documented API; self-host for load/privacy. Live transaction verified during validation |
| Own RPC/indexers | Native data for a specific network; coverage depends on configuration | Open-source software, infrastructure is not free; standard read methods, own ACL | Most controllable access, but not real-world attribution. No AML subscription required |
| Official incident advisories/court documents | Addresses/TXIDs in specific cases, sometimes ownership claims | Ordinary public documents; no universal AML API | Distinguish allegation, finding, conviction and date. Do not turn an address mention into guilt |

OFAC data page: https://ofac.treasury.gov/specially-designated-nationals-list-data-formats-data-schemas
Current standard XML: https://sanctionslistservice.ofac.treasury.gov/api/PublicationPreview/exports/SDN.XML
Schema: https://sanctionslistservice.ofac.treasury.gov/api/PublicationPreview/exports/XML.xsd
The Skill parser supports only standard SDN XML, not enhanced/advanced. It preserves Publish_Date, list entity UID and Digital Currency Address type.
For UK/EU/UN, start with the respective regime's official lists: https://www.gov.uk/government/publications/the-uk-sanctions-list ; https://www.sanctionsmap.eu/ ; https://main.un.org/securitycouncil/en/sanctions/information .
Their APIs/parsers are not implemented here, and complete crypto identifier coverage is not promised. Check primary designation, lists and ownership rules, not only addresses.

## Optional sources

### TRM Free Sanctions / Beacon Network

- Data: sanctions/address exposure; the current page also mentions tagged Beacon addresses. This is not full KYT/SoF.
- Current entry point: https://docs.trmlabs.com/guides/sanctions/introduction — contact form, documentation/instructions provided through onboarding.
- Legacy public docs: https://docs.sanctions.trmlabs.com/ — POST /public/v1/sanctions/screening; historically listed 1 req/s and 100/day without an increased quota. This does not confirm current terms for new access.
- The available page does not confirm a complete current network list for the free endpoint. Do not apply the commercial product's “hundreds of chains” to the free API; verify BTC/EVM/TRON/XRPL during integration.
- Obtain key/terms through official onboarding. Do not guess the base URL or use internal UI endpoints.
- Proprietary API; automate only the documented interface under issued terms. No credentialed live call was performed in this delivery; integration is not implemented.

### OpenSanctions

- Aggregated sanctions/PEP/entity relationships and CryptoWallet records with source provenance; not a transaction graph or every address belonging to a person.
- Chain support is determined by currency/network fields in specific records, not a promise of continuous BTC/EVM/TRON/XRPL coverage.
- Bulk without signup/key; formats documented at https://www.opensanctions.org/docs/bulk/ . Hosted API requires key/credits; free trial credits and public-interest grants are not a permanent free business plan.
- https://www.opensanctions.org/docs/commercial/exemption/ : bulk BY-NC 4.0 for non-commercial use. Compliance within a for-profit business requires a license even if screening itself is not sold.
- Self-hosting yente does not remove the data license. Hosted API limits depend on the account; a fixed free quota is unconfirmed.
- For a free professional scenario, use primary official datasets rather than bypassing the OpenSanctions license. Not implemented/not live-tested.

### Chainabuse

- Public/community and partner reports: scam/phishing/theft allegations, report IDs, evidence availability and verified/confidence attributes.
- Multi-chain; check the actual chain enum in the current endpoint/schema. Do not promise XRP Ledger or complete TRON coverage from the general term multi-chain.
- Standard API key after registration: **10 calls/month**, up to 50 reports per call. Partner speed limit 5000/hour applies to partner access, not the free allowance.
- Docs: https://docs.chainabuse.com/docs/welcome-to-chainabuse-api ; https://docs.chainabuse.com/docs/getting-started-2-1 .
- Proprietary API; use your own issued key and an authorized read endpoint. Public search is possible manually; scraping is not considered authorized.
- Complaints may be wrong/duplicated; absence of complaints guarantees nothing. Some evidence/private reports are unavailable to ordinary users.
- Credentialed live screening was not performed; adapter not implemented.

### GoPlus Security

- Malicious Address API: phishing, stealing, blackmail, mixer, sanctions and other categories; token security concerns technical contract risks, not AML origin.
- Docs: https://docs.gopluslabs.io/reference/addresscontractusingget_1 ; https://docs.gopluslabs.io/reference/response-details-1 .
- Documented GET https://api.gopluslabs.io/api/v1/address_security/{address}?chain_id={id}.
- Check networks using GET https://api.gopluslabs.io/api/v1/supported_chains?name=address_security. Live metadata returned Ethereum, BSC, Arbitrum, Polygon, Solana, opBNB, zkSync Era, Linea, Base, Scroll, Optimism, Avalanche, Cronos, Gnosis, Tron, KCC, FON, Robinhood, Stable. Do not claim BTC or XRP.
- Published free rate: 30 calls/minute https://docs.gopluslabs.io/reference/support . API docs show Bearer auth; some metadata is available without a key. This is not a promise of keyless production use.
- https://docs.gopluslabs.io/reference/api-license-agreement-new : attribution/branding, API key protection, prohibition on bypassing limits/data mining; direct commercial use of original data for revenue requires written permission. Obtain suitable access before professional automation.
- Only supported-chain retrieval was live-tested. A request with name=malicious_address returned HTTP200/code5000: an application error example, not empty coverage. Address screening is not implemented or claimed as tested.
- "0" means absence of a signal in the response, not proven cleanliness; empty/unsupported fields are unknown.

### Arkham Intelligence

- Entity/address labels, balances, transfers, visual graph and proprietary attribution; these are leads, not guaranteed owner identification.
- The website may offer free interactive access with an account; stable free UI limits are unpublished.
- The API currently requires account + plan + API key; from USD100 according to https://arkm.com/llms/guides/getting-access.md, with a possible trial, not a permanent free integration.
- https://arkm.com/api/ states 16 supported chains, but the available text representation did not reveal the full list. Verify BTC/EVM coverage by endpoint; do not assume TRON/XRP.
- https://arkm.com/api-terms-of-service/ contains restrictions on bots/AI as Authorized User and on scraping/data gathering. Agent use requires authorization under the applicable agreement. Do not extract private UI APIs.
- Not included in the free automated core; live API not tested.

## Explorers / RPC beyond BTC

| Source | Access and free limits | Material boundary |
|---|---|---|
| Etherscan V2 | Account/key, free 3 calls/s and 100000/day, selected chains only. https://docs.etherscan.io/rate-limits ; https://docs.etherscan.io/supported-chains | Some endpoints/chains are paid; free tier does not promise all EVM. API errors may be inside HTTP200. Adapter not implemented |
| Ethereum/EVM RPC | Own node or authorized hosted free endpoint; quotas/key depend on operator | No standard address history; traces/archive state may be absent. Read-only examples in chains.md, not live-tested |
| TronGrid / TRONSCAN | API key for production, free allocation per dashboard; current docs do not specify a universal quota. https://developers.tron.network/reference/rate-limits | Keyless access may be limited/rejected, 403/429 and body Error; TRONSCAN labels are not primary attribution. Not live-tested |
| XRPL RPC / explorer | https://xrpl.org/docs/tutorials/public-servers ; non-commercial public nodes without key, operator-specific quotas | Ripple public nodes are not for sustained/business use. For business, use own/authorized hosting. Ledger range/pruning, tags and delivered_amount are mandatory. Not live-tested |

Every network request reveals interest in an address/IP to the provider. For sensitive investigations, prefer a local snapshot/own node.

## Commercial extension without vendor dependency

Connect only documented APIs and authorized accounts. Normalize responses into report sources/evidence/attributions/flows/exposures.
Preserve original category/score, indirect exposure methodology, timestamps, chain coverage, direction, volume denominator and confidence.
Handle auth failures, quota, paging, schema drift and application errors. Do not simulate data when unavailable.
Paid TRM/Chainalysis/Elliptic and others may add clustering, service labels, cross-chain mapping, historical intelligence and monitoring.
They do not remove the CEX internal ledger boundary, attribution errors, legal assessment or the need for SoF documents.
