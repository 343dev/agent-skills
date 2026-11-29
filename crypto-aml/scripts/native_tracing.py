"""Bounded native-chain checks for THORChain endpoint references."""
import copy
import hashlib
import json
import re
from pathlib import Path
from urllib.request import urlopen

import collect
import collection
from identity import merge_node

HEX64 = re.compile(r"[0-9a-fA-F]{64}\Z")


def adopt_packet(report, normalized, namespace):
    """Merge a normalized collection packet and retain its real provenance."""
    if not isinstance(report, dict) or not isinstance(normalized, dict):
        raise ValueError("report and normalized must be objects")
    if not isinstance(namespace, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", namespace):
        raise ValueError("namespace must be 1..40 safe identifier characters")
    # Apply all changes to a copy. A conflict must not leave partial packet data.
    target = copy.deepcopy(report)
    normalized = copy.deepcopy(normalized)
    from identity import canonicalize_report
    canonicalize_report(normalized)
    for key in ("sources", "evidence", "nodes", "transactions", "flows"):
        target.setdefault(key, [])
        if not isinstance(target[key], list):
            raise ValueError(key + " must be an array")
    source_map, evidence_map = {}, {}
    for source in normalized.get("sources", []):
        old = source.get("id")
        if not isinstance(old, str): raise ValueError("Packet source needs an ID")
        new = namespace + "-" + old; source_map[old] = new
        target["sources"].append({**source, "id": new})
    for evidence in normalized.get("evidence", []):
        old = evidence.get("id")
        if not isinstance(old, str): raise ValueError("Packet evidence needs an ID")
        new = namespace + "-" + old; evidence_map[old] = new
        cloned = {**evidence, "id": new}
        if cloned.get("source_id") in source_map: cloned["source_id"] = source_map[cloned["source_id"]]
        if "supporting_source_ids" in cloned:
            cloned["supporting_source_ids"] = [source_map.get(x, namespace + "-" + str(x)) for x in cloned["supporting_source_ids"]]
        target["evidence"].append(cloned)
    existing_nodes = {n.get("id"): n for n in target["nodes"] if isinstance(n, dict)}
    for node in normalized.get("nodes", []):
        cloned = dict(node); ident = cloned.get("id")
        if ident in existing_nodes: merge_node(existing_nodes[ident], cloned)
        else: target["nodes"].append(cloned); existing_nodes[ident] = cloned
    ignored = {"source_id", "supporting_source_ids", "evidence_ids", "explorer_url"}
    by_id = {t.get("id"): t for t in target["transactions"] if isinstance(t, dict)}
    tx_map = {}
    for transaction in normalized.get("transactions", []):
        cloned = dict(transaction); ident = cloned.get("id")
        if not isinstance(ident, str): raise ValueError("Packet transaction needs a canonical event ID")
        cloned["source_id"] = source_map.get(cloned.get("source_id"), namespace + "-" + str(cloned.get("source_id")))
        cloned["evidence_ids"] = [evidence_map.get(x, namespace + "-" + str(x)) for x in cloned.get("evidence_ids", [])]
        cloned["supporting_source_ids"] = [source_map.get(x, namespace + "-" + str(x)) for x in cloned.get("supporting_source_ids", [])]
        prior = by_id.get(ident)
        if prior:
            if {k:v for k,v in prior.items() if k not in ignored} != {k:v for k,v in cloned.items() if k not in ignored}:
                raise ValueError("Conflicting canonical event: " + ident)
            prior["evidence_ids"] = list(dict.fromkeys(prior.get("evidence_ids", []) + cloned["evidence_ids"]))
            prior["supporting_source_ids"] = list(dict.fromkeys(prior.get("supporting_source_ids", []) + [cloned["source_id"]] + cloned["supporting_source_ids"]))
        else: target["transactions"].append(cloned); by_id[ident] = cloned
        tx_map[ident] = ident
    flow_ids = {f.get("id") for f in target["flows"] if isinstance(f, dict)}
    for flow in normalized.get("flows", []):
        cloned = dict(flow)
        cloned["source_id"] = source_map.get(cloned.get("source_id"), namespace + "-" + str(cloned.get("source_id")))
        cloned["evidence_ids"] = [evidence_map.get(x, namespace + "-" + str(x)) for x in cloned.get("evidence_ids", [])]
        if cloned.get("transaction_id") in tx_map: cloned["transaction_id"] = tx_map[cloned["transaction_id"]]
        cloned["supporting_source_ids"] = [source_map.get(x, namespace + "-" + str(x)) for x in cloned.get("supporting_source_ids", [])]
        if cloned.get("id") not in flow_ids: target["flows"].append(cloned); flow_ids.add(cloned.get("id"))
    report.clear()
    report.update(target)
    return {"source_ids": source_map, "evidence_ids": evidence_map, "transaction_ids": tx_map}


def _network(chain):
    return {'ETH': 'ethereum-mainnet', 'ETHEREUM': 'ethereum-mainnet',
            'XRP': 'xrpl-mainnet', 'XRPL': 'xrpl-mainnet',
            'BTC': 'bitcoin-mainnet', 'BITCOIN': 'bitcoin-mainnet'}[chain]


def _key(value):
    return str(value or "").lower().removeprefix("0x")


def _raw_amount(value):
    if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
        return str(value)
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,100}", value):
        return value
    return None


def _coins(endpoint, asset):
    return [coin for coin in endpoint.get("coins", [])
            if isinstance(coin, dict) and str(coin.get("asset", "")).upper() == asset]


def _evidence(report, source, directory, observation, suffix, *, add_source=True):
    eid = "THOR-N" + str(len([e for e in report.setdefault("evidence", [])
                              if str(e.get("id", "")).startswith("THOR-N")]) + 1)
    source["evidence_id"] = eid
    if add_source:
        report.setdefault("sources", []).append(source)
    report["evidence"].append({"id": eid, "source_id": source["id"], "kind": "onchain",
        "observed_at": source.get("retrieved_at"), "locator": (Path(directory) / source["artifact"]).resolve().as_uri() + suffix,
        "artifact_sha256": source.get("sha256"), "observation": observation})
    return eid


def verify_native_actions(report, directory, *, opener=urlopen, max_requests=40):
    """Check referenced native ETH, XRP and BTC transaction endpoints.

    Mutates and returns report. Source payloads are retained in directory; failures
    are per-check and do not stop later checks. A protocol reference is not proof
    of execution, vault ownership, taint, or economic origin.
    """
    if type(max_requests) is not int or not 1 <= max_requests <= 100:
        raise ValueError("max_requests must be an integer from 1 to 100")
    outdir = Path(directory)
    outdir.mkdir(parents=True, exist_ok=True)
    collector = collection.Collector(outdir, opener=opener, max_requests=max_requests,
                                     max_seconds=120)
    results = []
    packet_base = len(report.get('sources', []))
    tasks = []
    for action in report.get("protocol_actions", []):
        if not isinstance(action, dict):
            continue
        for side, endpoints in (("in", action.get("in", [])), ("out", action.get("out", []))):
            for index, endpoint in enumerate(endpoints if isinstance(endpoints, list) else []):
                if not isinstance(endpoint, dict):
                    continue
                chain = str(endpoint.get("chain", "")).upper()
                txid = endpoint.get("txID")
                if chain in ("ETH", "ETHEREUM", "XRP", "XRPL", "BTC", "BITCOIN"):
                    tasks.append((action, side, index, endpoint, chain, txid))
    subject = _key(report.get('subject') or '')
    tasks.sort(key=lambda task: not any(_key(e.get('txID') or '') == subject
                                        for e in task[0].get('in', []) + task[0].get('out', [])))
    for action, side, index, endpoint, chain, txid in tasks:
        item = {"protocol_action_id": action.get("id"), "endpoint": side, "endpoint_index": index,
                "chain": chain, "protocol_txid": txid, "status": "unavailable",
                "evidence_ids": [], "limitations": ["Protocol reference alone does not establish execution, vault taint, or economic origin."]}
        results.append(item)
        if collector.request_count >= collector.max_requests:
            item.update(status='not_queried', error='Request budget exhausted.')
            continue
        source_start = len(collector.sources)
        native = None
        adopted_sources = {}
        try:
            if not isinstance(txid, str) or not HEX64.fullmatch(_key(txid)):
                raise collect.DataError("Invalid or missing protocol transaction ID.")
            key = _key(txid)
            if chain in ("ETH", "ETHEREUM"):
                # evm_tx checks transaction and receipt identity and block agreement.
                checked = collection.evm_tx(collector, "ethereum", "0x" + key)
                tx, receipt = checked["transaction"], checked["receipt"]
                target = endpoint.get("address")
                coins = _coins(endpoint, "ETH.ETH")
                amount = _raw_amount(tx.get("value"))
                # RPC value is hexadecimal; convert to integer wei.
                amount = str(int(tx["value"], 16)) if isinstance(tx.get("value"), str) and re.fullmatch(r"0x[0-9a-fA-F]+", tx["value"]) else amount
                expected = [str(int(c["amount_raw"]) * 10**10) for c in coins
                            if isinstance(c.get("amount_raw"), str) and c["amount_raw"].isdigit()]
                address = tx.get("from" if side == "in" else "to")
                address_matches = bool(address and target and address.lower() == target.lower())
                matched = (address_matches and
                           amount in expected and
                           collection.quantity(receipt.get("status")) == 1)
                if matched:
                    block = collector.rpc(collection.EVM['ethereum'][1], 'eth_getBlockByNumber', [tx['blockNumber'], False], evm=True)
                    if not isinstance(block, dict) or block.get('hash') != tx['blockHash']:
                        raise collect.DataError('EVM block identity does not match the receipt.')
                    from normalize import Normalizer, iso
                    native = Normalizer('ethereum-mainnet')
                    native.evm(tx, receipt, iso(collection.quantity(block.get('timestamp'))),
                               collector.sources[source_start + 1],
                               (outdir / collector.sources[source_start + 1]['artifact']).resolve().as_uri(), {})
                item['limitations'].append('Receipt and block inclusion were checked. A finalized-block or safe-block policy was not applied.')
                item.update(status="matched" if matched else "mismatch", native_txid=key,
                    canonical_transaction_id=("ethereum-mainnet:0x" + key + ":native") if matched else None,
                    native_amount_raw=amount, native_address=address, confirmed=matched,
                    match_fields={"txid": True, "address": address_matches,
                                  "amount": amount in expected,
                                  "successful_receipt": collection.quantity(receipt.get("status")) == 1})
            elif chain in ("XRP", "XRPL"):
                row = collection.xrpl_row(collector.rpc(collection.XRPL, "tx", [{"transaction": key.upper(), "binary": False, "api_version": 2}]))
                tx, delivered = row["transaction"], row.get("delivered_amount")
                coins = _coins(endpoint, "XRP.XRP")
                amount = delivered.get("amount_raw") if delivered and delivered.get("asset") == "XRP" else None
                expected = [str(int(c["amount_raw"]) // 100) for c in coins
                            if isinstance(c.get("amount_raw"), str) and c["amount_raw"].isdigit()
                            and int(c["amount_raw"]) % 100 == 0]
                address = tx.get("Account" if side == "in" else "Destination")
                address_matches = bool(address and address == endpoint.get("address"))
                matched = (row["txid"].upper() == key.upper() and row["validated"] is True and
                           tx.get("TransactionType") == "Payment" and row["meta"].get("TransactionResult") == "tesSUCCESS" and
                           address_matches and amount is not None and
                           amount in expected)
                if matched and isinstance(tx.get('date'), int):
                    from normalize import Normalizer
                    native = Normalizer('xrpl-mainnet')
                    native.xrpl({'tx_json': tx, 'hash': row['txid'], 'validated': row['validated'], 'meta': row['meta']},
                                collector.sources[source_start],
                                (outdir / collector.sources[source_start]['artifact']).resolve().as_uri())
                item.update(status="matched" if matched else "mismatch", native_txid=row["txid"],
                    canonical_transaction_id=("xrpl-mainnet:" + row['txid'] + ":delivered") if matched else None,
                    native_amount_raw=amount, native_address=address, confirmed=matched,
                    match_fields={"txid": row["txid"].upper() == key.upper(), "validated_successful_payment": bool(row["validated"] and row["meta"].get("TransactionResult") == "tesSUCCESS"),
                                  "address": address_matches, "amount": amount in expected})
            else:
                base = "https://blockstream.info/api/tx/" + key
                raw_tx = collector.get(base)
                tx_source = collector.sources[-1]
                require_tx = collect.btc_transaction(json.dumps(raw_tx).encode(), key)
                coins = _coins(endpoint, "BTC.BTC")
                if side == 'in':
                    inputs = require_tx['inputs']
                    sender = endpoint.get('address')
                    # The vault output gives the received amount, not input allocation.
                    # Refuse multi-sender and change-to-sender allocations.
                    sender_matches = bool(sender and all((row.get('prevout') or {}).get('scriptpubkey_address') == sender
                                                         for row in inputs))
                    outputs = [out for out in require_tx['outputs'] if out.get('address') and out['address'] != sender]
                    amount_matches = len(outputs) == 1 and any(c.get('amount_raw') == outputs[0]['amount_raw'] for c in coins)
                    confirmed = require_tx['status'].get('confirmed') is True
                    matched = sender_matches and amount_matches and confirmed
                    item.update(status='matched' if matched else 'mismatch' if confirmed else 'unconfirmed',
                                native_txid=key, confirmed=matched, native_address=sender,
                                match_fields={'txid': True, 'address': sender_matches, 'amount': amount_matches})
                    item['limitations'].append('BTC inbound requires one observed sender and one non-change address output. Input allocation is not inferred.')
                    if matched:
                        from normalize import Normalizer
                        native = Normalizer('bitcoin-mainnet')
                        native.btc(raw_tx, tx_source, (outdir / tx_source['artifact']).resolve().as_uri())
                        item['canonical_transaction_id'] = 'bitcoin-mainnet:' + key + ':vout/' + str(outputs[0]['vout'])
                matches = [output for output in require_tx["outputs"] if output.get("address") == endpoint.get("address") and
                           any(coin.get("amount_raw") == output["amount_raw"] for coin in coins)]
                if side == 'out':
                    item.update(native_txid=key, confirmed=False, matches=matches)
                if side == 'out' and len(matches) != 1:
                    item.update(status="mismatch", limitations=item["limitations"] + ["BTC endpoint does not identify one exact address-and-amount output."])
                elif side == 'out':
                    vout = matches[0]["vout"]
                    spend = collector.get(base + "/outspend/" + str(vout))
                    if not isinstance(spend, dict) or type(spend.get("spent")) is not bool:
                        raise collect.DataError("Invalid Esplora outspend response.")
                    item.update(canonical_transaction_id="bitcoin-mainnet:" + key + ":vout/" + str(vout),
                                vout=vout, outspend=spend, spending_txid=spend.get("txid"),
                                confirmed=require_tx['status'].get('confirmed') is True,
                                status="matched" if require_tx["status"].get("confirmed") else "unconfirmed")
                    if spend["spent"]:
                        if not isinstance(spend.get("txid"), str) or not HEX64.fullmatch(spend["txid"]):
                            raise collect.DataError("Spent output has no valid spending transaction ID.")
                        spending_payload = collector.get("https://blockstream.info/api/tx/" + spend["txid"])
                        spending_source = collector.sources[-1]
                        spending = collect.btc_transaction(json.dumps(spending_payload).encode(), spend["txid"])
                        item["spending_transaction_status"] = spending["status"]
                        consumes = any(vin.get("txid", "").lower() == key.lower() and vin.get("vout") == vout
                                       for vin in spending["inputs"])
                        item["spending_transaction_consumes_outpoint"] = consumes
                        if not consumes:
                            raise collect.DataError("Reported spending transaction does not consume the exact checked outpoint.")
                    # Normalize confirmed native transactions into canonical graph events.
                    from normalize import Normalizer
                    native = Normalizer("bitcoin-mainnet")
                    for payload, source_record in ((raw_tx, tx_source),):
                        if payload.get("status", {}).get("confirmed") is True:
                            source_record.update(scope="Exact Bitcoin transaction response referenced by a protocol endpoint.")
                            native.btc(payload, source_record, (outdir / source_record["artifact"]).resolve().as_uri())
                    if spend.get("spent") and spending["status"].get("confirmed") is True:
                        spending_source.update(scope="Exact reported Bitcoin spender transaction; exact referenced outpoint consumption verified.")
                        native.btc(spending_payload, spending_source, (outdir / spending_source["artifact"]).resolve().as_uri())
                    packet = {"sources": [s for s in collector.sources[source_start:] if s.get("artifact")],
                              "evidence": native.evidence, "nodes": list(native.nodes.values()),
                              "transactions": list(native.transactions.values()), "flows": native.flows}
                    for evidence in packet["evidence"]:
                        evidence["semantic"] = {"subjects": [{"object": key, "network": "bitcoin-mainnet"}],
                                                 "verification": "observed_chain_response",
                                                 "limitations": list(item["limitations"])}
                    item["limitations"].append("An outspend check identifies a spender if reported; it does not establish economic continuity or ownership.")
                    for evidence in packet['evidence']:
                        evidence['semantic']['limitations'] = list(item['limitations'])
                    adopted_sources = adopt_packet(report, packet, "NTRACE-P" + str(packet_base + len(results)))['source_ids']
            if native is not None and not adopted_sources:
                packet = {'sources': collector.sources[source_start:], 'evidence': native.evidence,
                          'nodes': list(native.nodes.values()), 'transactions': list(native.transactions.values()), 'flows': native.flows}
                for source in packet['sources']:
                    source.setdefault('scope', 'Exact native transaction and execution verification.')
                for evidence in packet['evidence']:
                    evidence['semantic'] = {'subjects': [{'object': txid, 'network': _network(chain)}],
                                            'verification': 'observed_chain_response', 'limitations': list(item['limitations'])}
                adopted_sources = adopt_packet(report, packet, 'NTRACE-P' + str(packet_base + len(results)))['source_ids']
            # Attach exact source evidence references created by this verification run.
            for source in collector.sources[source_start:]:
                existing_id = adopted_sources.get(source['id'])
                source = dict(source, id=existing_id or "NTRACE-S" + str(len(report.get("sources", [])) + 1))
                if source.get("artifact"):
                    source.update(scope="Exact native transaction verification for one referenced protocol endpoint.")
                    eid = _evidence(report, source, outdir, "Native-chain response retained for protocol endpoint check.", "", add_source=existing_id is None)
                    report["evidence"][-1]["semantic"] = {"subjects": [{"object": key, "network": _network(chain)}], "verification": "observed_chain_response", "limitations": list(item["limitations"])}
                    item["evidence_ids"].append(eid)
            if item["status"] == "unavailable":
                item["status"] = "checked"
        except Exception as exc:
            item["status"] = "unavailable"
            item["error"] = type(exc).__name__ + ": " + str(exc)
            for source in collector.sources[source_start:]:
                source["id"] = "NTRACE-S" + str(len(report.get("sources", [])) + 1)
                if source.get("artifact"):
                    source.update(scope="Exact native transaction verification for one referenced protocol endpoint; check incomplete.")
                    eid = _evidence(report, source, outdir, "Native-chain response retained; check incomplete.", "")
                    report["evidence"][-1]["semantic"] = {"subjects": [{"object": str(txid), "network": _network(chain)}], "verification": "observed_chain_response", "limitations": list(item["limitations"])}
                    item["evidence_ids"].append(eid)
        item["evidence_ids"] = sorted(set(item["evidence_ids"]))
    # Keep observations separate from executed graph events. Only normalize verified,
    # confirmed native transfers into the report graph.
    report.setdefault("native_observations", [])
    for item in results:
        observation = {"id": "NTRACE-O" + str(len(report["native_observations"]) + 1),
                       "chain": _network(item["chain"]), "txid": item.get("native_txid", item.get("protocol_txid")),
                       "confirmed": item["status"] == "matched" and item.get("confirmed") is True, "status": item["status"],
                       "endpoint": item["endpoint"], "endpoint_index": item["endpoint_index"],
                       "protocol_action_id": item.get("protocol_action_id"), "evidence_ids": item.get("evidence_ids", []),
                       "scope": "Referenced protocol endpoint transaction only.",
                       "limitations": list(item["limitations"])}
        report["native_observations"].append(observation)
    report["native_protocol_checks"] = results
    from protocol_evidence import action_links
    action_links(report)
    report["native_tracing_analysis"] = {
        "subject": report.get("subject"),
        "protocol_action_ids": sorted({item["protocol_action_id"] for item in results if item.get("protocol_action_id")}),
        "check_evidence_ids": sorted({eid for item in results for eid in item.get("evidence_ids", [])}),
        "scope": "Native checks of referenced protocol endpoints only. These observations do not expand the main subject history check.",
        "limitations": ["Protocol references do not prove vault taint, economic origin, or confirmed execution.",
                        "Native endpoint evidence is about the referenced transaction, not automatically about the report subject."]}
    report.setdefault("limitations", []).append("Automatic native checks are bounded observations. Protocol references do not prove vault taint, economic origin, or confirmed execution by themselves.")
    return report
