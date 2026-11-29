"""Bounded THORChain observations from Midgard and THORNode; no attribution."""
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen

# Public gateways linked by the official THORChain querying guide.
# MIDGARD excludes /v2 because request paths include that API version.
MIDGARD = "https://gateway.liquify.com/chain/thorchain_midgard"
THORNODE = "https://gateway.liquify.com/chain/thorchain_api"
HEX64 = re.compile(r"(?:0x)?[0-9a-fA-F]{64}\Z")
MAX_BODY = 8 * 1024 * 1024


def _json_request(url, opener=urlopen, on_attempt=None, max_attempts=3):
    from urllib.error import HTTPError
    request = Request(url, headers={"User-Agent": "crypto-aml/1.5 (read-only evidence collection)"})
    for attempt in range(max_attempts):
        if on_attempt:
            on_attempt()
        try:
            with opener(request, timeout=20) as response:
                body = response.read(MAX_BODY + 1)
                if len(body) > MAX_BODY:
                    raise ValueError("Response exceeds 8 MiB limit.")
                return body, json.loads(body), getattr(response, "acquisition", {})
        except TimeoutError:
            if attempt == max_attempts - 1:
                raise
            time.sleep(2**attempt)
        except HTTPError as error:
            if error.code not in (429,500,502,503,504) or attempt == max_attempts - 1:raise
            retry=error.headers.get('Retry-After','') if error.headers else ''
            time.sleep(min(10,int(retry)) if retry.isdigit() else 2**attempt)


def _amount(value):
    if isinstance(value, str) and re.fullmatch(r"[0-9]{1,80}", value):
        return value
    return None


def _coins(values):
    if not isinstance(values, list):
        return []
    result = []
    for coin in values:
        if isinstance(coin, dict) and isinstance(coin.get("asset"), str):
            result.append({"asset": coin["asset"], "amount_raw": _amount(coin.get("amount")),
                           "decimals": 8, "unit": "THORChain base units"})
    return result


def _endpoint(row):
    txid = row.get("txID") if isinstance(row.get("txID"), str) else None
    # Midgard uses an all-zero txID for absent transaction references.
    if txid == '' or txid and txid.lower().removeprefix("0x") == "0" * 64:
        txid = None
    chain = row.get("chain") if isinstance(row.get("chain"), str) else None
    if chain:
        chain = chain.upper()
    else:
        chain = next((c['asset'].split('.', 1)[0].split('~', 1)[0].upper()
                      for c in row.get('coins', [])
                      if isinstance(c, dict) and isinstance(c.get('asset'), str)), None)
    return {"txID": txid,
            "address": row.get("address") if isinstance(row.get("address"), str) else None,
            "chain": chain,
            "network": row.get("network", "").lower() if isinstance(row.get("network"), str) else None,
            "coins": _coins(row.get("coins")),
            **{key: row[key] for key in ('affiliate', 'height') if key in row}}


def _stable_inbound(endpoint):
    coins = sorted((coin.get("asset", "").upper(), coin.get("amount_raw"))
                   for coin in endpoint.get("coins", []))
    return json.dumps({"txID": endpoint["txID"].lower().removeprefix("0x"),
                       "chain": endpoint.get("chain"), "network": endpoint.get("network"),
                       "address": endpoint.get("address"), "coins": coins},
                      sort_keys=True, separators=(",", ":"))


def _action(raw, evidence_id, query_key, offset, index, *, event_id=None, network="mainnet"):
    """Normalize an indexed Midgard row; action identity is not a transaction hash."""
    if not isinstance(raw, dict):
        raise ValueError("Midgard action must be an object.")
    for field in ("type", "status", "date", "height"):
        if field in raw and not isinstance(raw[field], (str, int)):
            raise ValueError("Invalid Midgard action field: " + field)
    if not isinstance(raw.get("in"), list) or not isinstance(raw.get("out"), list):
        raise ValueError("Midgard action needs in and out arrays.")
    if not raw["in"] and not raw["out"]:
        raise ValueError("Midgard action has no transaction endpoints.")
    inputs = [_endpoint(x) for x in raw["in"] if isinstance(x, dict)]
    outputs = [_endpoint(x) for x in raw["out"] if isinstance(x, dict)]
    if len(inputs) != len(raw["in"]) or len(outputs) != len(raw["out"]):
        raise ValueError("Midgard endpoint must be an object.")
    for endpoint in inputs + outputs:
        if endpoint["txID"] is not None and not HEX64.fullmatch(endpoint["txID"]):
            raise ValueError("Invalid Midgard endpoint transaction ID.")
    metadata = raw.get("metadata", {})
    if not isinstance(metadata, dict):
        raise ValueError("Midgard metadata must be an object.")
    canonical = json.dumps(raw, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    observation_digest = hashlib.sha256(canonical).hexdigest()
    inbound_identity = sorted(_stable_inbound(endpoint) for endpoint in inputs
                               if endpoint.get("txID"))
    inbound_refs = sorted({
        json.dumps({"network": endpoint["network"], "chain": endpoint["chain"],
                    "txID": endpoint["txID"].lower().removeprefix("0x")},
                   sort_keys=True, separators=(",", ":"))
        for endpoint in inputs if endpoint["txID"]
    })
    operation = raw.get("type") if isinstance(raw.get("type"), str) else "unknown"
    if isinstance(event_id, str) and event_id.isdigit() and event_id:
        identity_material = json.dumps(["THORChain", network.lower(), "event_id", event_id],
                                       separators=(",", ":"))
        identity_quality = "protocol_event"
    elif inbound_refs and all(endpoint["txID"] for endpoint in inputs):
        # Preserve the existing hash/chain/network candidate key. Inbound details
        # below are a collision discriminator, not part of the candidate ID.
        identity_material = json.dumps(["THORChain", network.lower(), inbound_refs, operation],
                                       sort_keys=True, separators=(",", ":"))
        identity_quality = "inbound_candidate"
    else:
        # Rows without inbound references cannot be safely reconciled across observations.
        identity_material = json.dumps(["THORChain", "uncertain-observation", evidence_id, query_key,
                                        offset, index, observation_digest], separators=(",", ":"))
        identity_quality = "uncertain_observation"
    identity = hashlib.sha256(identity_material.encode()).hexdigest()
    date_value = raw.get('date')
    if isinstance(date_value, str) and date_value.isdigit():
        from datetime import datetime, timezone
        date_value = datetime.fromtimestamp(int(date_value) // 1000000000, timezone.utc).isoformat()
    return {"id": "thor-action-" + identity, "protocol": "THORChain",
            "identity_quality": identity_quality, "observation_digest": observation_digest,
            "inbound_fingerprint": hashlib.sha256(json.dumps(inbound_identity,
                sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
            "observation_history": [{"digest": observation_digest, "evidence_id": evidence_id,
                                     "observed_at": _now(), "source": "midgard",
                                     "status": raw.get("status") if isinstance(raw.get("status"), str) else "unknown",
                                     "in_refs": inbound_refs,
                                     "out_refs": sorted({(endpoint["txID"] or "").lower().removeprefix("0x")
                                                          for endpoint in outputs if endpoint["txID"]})}],
            "reconciliation_status": "observed",
            "operation": operation,
            "status": raw.get("status") if isinstance(raw.get("status"), str) else "unknown",
            "time": date_value if isinstance(date_value, str) else None,
            "height": str(raw["height"]) if raw.get("height") is not None else None,
            "in": inputs, "out": outputs, "metadata": metadata,
            "midgard_action_index": index, "event_id": event_id,
            "identity_network": network.lower() if isinstance(network, str) else "mainnet",
            "evidence_ids": [evidence_id]}


def reconcile_actions(actions, incoming):
    """Reconcile repeated Midgard observations without treating uncertain matches as facts."""
    for observed in incoming:
        if observed.get('operation') == 'transaction_status':
            current = next((a for a in actions if a.get('id') == observed['id']), None)
            if current is None:
                observed['status_observations'] = [{'observed_at': _now(),
                    'evidence_ids': observed.get('evidence_ids', []), 'response': observed['thornode_status']}]
                actions.append(observed)
            else:
                current['evidence_ids'] = sorted(set(current.get('evidence_ids', []) + observed.get('evidence_ids', [])))
                history = current.setdefault('status_observations', [])
                repeat = next((item for item in history if item.get('response') == observed['thornode_status']), None)
                if repeat is None:
                    history.append({'observed_at': _now(), 'evidence_ids': observed.get('evidence_ids', []),
                                    'response': observed['thornode_status']})
                else:
                    repeat['last_observed_at'] = _now()
                    repeat['evidence_ids'] = sorted(set(repeat.get('evidence_ids', []) + observed.get('evidence_ids', [])))
                current['thornode_status'] = observed['thornode_status']
            continue
        match = next((item for item in actions if item.get("id") == observed.get("id")), None)
        if match is None and observed.get('identity_quality') == 'protocol_event':
            candidates = [a for a in actions if a.get('identity_quality') == 'inbound_candidate'
                          and a.get('observation_digest') == observed.get('observation_digest')]
            if len(candidates) == 1:
                match = candidates[0]
                match['id'] = observed['id']
                match['event_id'] = observed['event_id']
                match['identity_quality'] = 'protocol_event'
        if match is None and observed.get('identity_quality') == 'inbound_candidate':
            candidates = [a for a in actions if a.get('identity_quality') == 'protocol_event'
                          and a.get('observation_digest') == observed.get('observation_digest')]
            if len(candidates) == 1:
                match = candidates[0]
        if match is None:
            actions.append(observed)
            continue
        if (match.get('identity_quality') == 'protocol_event' and observed.get('identity_quality') == 'protocol_event'
                and (match.get('operation') != observed.get('operation') or
                     match.get('inbound_fingerprint') != observed.get('inbound_fingerprint'))):
            match['reconciliation_status'] = 'conflicting'
            match.setdefault('state_conflicts', []).append({'previous_operation': match.get('operation'),
                'observed_operation': observed.get('operation'), 'reason': 'Protocol event fields disagree.',
                'evidence_ids': observed.get('evidence_ids', [])})
        # A candidate key is not proof of a unique Midgard operation. Exact
        # observations are safe to deduplicate; changed observations remain
        # separate unless their inbound operation is explicitly unambiguous.
        same = match.get("observation_digest") == observed.get("observation_digest")
        if observed.get('identity_quality') == 'inbound_candidate' and match.get('reconciliation_status') == 'ambiguous':
            repeats = [a for a in actions if a.get('observation_digest') == observed.get('observation_digest')
                       and a.get('inbound_fingerprint') == observed.get('inbound_fingerprint')]
            if len(repeats) == 1:
                match = repeats[0]
                same = True
        proven = match.get("identity_quality") == "protocol_event" and observed.get("identity_quality") == "protocol_event"
        if match.get("identity_quality") != "inbound_candidate" and not same and not proven:
            observed['id'] += '-observation-' + str(len(actions))
            actions.append(observed)
            continue
        if not same and match.get("identity_quality") == "inbound_candidate":
            # Keep the first candidate intact and retain the other observation
            # under its own evidence-scoped identity. Never union uncertain rows.
            observed['candidate_action_id'] = observed['id']
            observed["id"] = observed["id"] + "-uncertain-" + observed['observation_digest'][:20]
            observed["identity_quality"] = "ambiguous_candidate"
            observed["reconciliation_status"] = "ambiguous"
            actions.append(observed)
            match["reconciliation_status"] = "ambiguous"
            continue
        match["evidence_ids"] = sorted(set(match.get("evidence_ids", []) + observed.get("evidence_ids", [])))
        history = match.setdefault("observation_history", [])
        for item in observed.get("observation_history", []):
            if item not in history:
                history.append(item)
        for side in ("in", "out"):
            endpoints = match.setdefault(side, [])
            observed_addresses = {e.get('address') for e in observed.get(side, []) if e.get('txID')}
            endpoints[:] = [e for e in endpoints if e.get('txID') or e.get('address') not in observed_addresses]
            for endpoint in observed.get(side, []):
                if endpoint not in endpoints:
                    endpoints.append(endpoint)
        match["observation_digest"] = observed.get("observation_digest", match.get("observation_digest"))
        old_status, new_status = match.get("status"), observed.get("status")
        terminal = {"success", "completed", "refunded", "failed", "error"}
        if old_status in terminal and new_status in terminal and old_status != new_status:
            match["reconciliation_status"] = "conflicting"
            match.setdefault("state_conflicts", []).append({"previous": old_status,
                "observed": new_status, "evidence_ids": observed.get("evidence_ids", [])})
        elif old_status in terminal and new_status in {"pending", "incomplete"}:
            match.setdefault("limitations", []).append(
                "A later response regressed from a terminal status. Retain the terminal state and review indexing delay.")
        elif new_status not in (None, "unknown"):
            match["status"] = new_status
        if observed.get("metadata") is not None:
            match["metadata"] = observed["metadata"]
        if match.get("reconciliation_status") not in ('conflicting', 'ambiguous'):
            match["reconciliation_status"] = "reconciled" if len(history) > 1 else "observed"
    return actions


def graph_projection(report):
    """Return protocol actions and cross-chain links in separate arrays."""
    return {"protocol_actions": report.get("protocol_actions", []),
            "cross_chain_links": report.get("cross_chain_links", [])}


def validate_links(report):
    """Return errors for malformed protocol observations and observed action links."""
    errors = []
    if not isinstance(report, dict):
        return ["Report must be an object."]
    actions, links = report.get("protocol_actions", []), report.get("cross_chain_links", [])
    if not isinstance(actions, list) or not isinstance(links, list):
        return ["protocol_actions and cross_chain_links must be arrays."]
    action_ids = set()
    for action in actions:
        if not isinstance(action, dict) or not isinstance(action.get("id"), str) or not action["id"]:
            errors.append("Protocol action needs an ID.")
            continue
        if action["id"] in action_ids:
            errors.append("Duplicate protocol action ID: " + action["id"])
        action_ids.add(action["id"])
        if action.get("protocol") != "THORChain":
            errors.append("Protocol action must identify THORChain.")
        if not isinstance(action.get("status"), str) or not action["status"]:
            errors.append("Protocol action status must be explicit, including unknown.")
        for side in ("in", "out"):
            if not isinstance(action.get(side), list):
                errors.append("Protocol action " + side + " must be an array.")
    link_ids = set()
    for link in links:
        if not isinstance(link, dict) or not all(isinstance(link.get(k), str) and link[k] for k in ("id", "from", "to")):
            errors.append("Cross-chain link needs id, from and to strings.")
            continue
        if link["id"] in link_ids:
            errors.append("Duplicate cross-chain link ID: " + link["id"])
        link_ids.add(link["id"])
        if link["from"] == link["to"]:
            errors.append("Cross-chain link endpoints must differ.")
        if link.get("relation") not in ("observed", "hypothesis"):
            errors.append("Cross-chain link relation must be observed or hypothesis.")
        if link.get("relation") == "observed" and not link.get("evidence_ids"):
            errors.append("Observed cross-chain links need evidence IDs.")
        if link.get("edge_semantics") == "onchain":
            errors.append("Cross-chain links cannot claim direct on-chain semantics.")
    return errors


def _now():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _get_subjects(report):
    subjects = []
    value = report.get("subject")
    if isinstance(value, dict):
        value = value.get("address")
    if isinstance(value, str) and value:
        subjects.append(value)
    for node in report.get("nodes", []):
        if isinstance(node, dict) and node.get("kind") == "address":
            value = node.get("address", node.get("id"))
            if isinstance(value, str) and value and value not in subjects:
                subjects.append(value)
    return subjects


def _action_page(data, page_size):
    """Validate the actions envelope. A count of -1 means an unknown total."""
    if not isinstance(data, dict) or not isinstance(data.get('actions'), list):
        raise ValueError('Invalid Midgard actions envelope.')
    if len(data['actions']) > page_size:
        raise ValueError('Midgard page exceeds requested limit.')
    count = data.get('count')
    if count is not None:
        if type(count) is int:
            pass
        elif isinstance(count, str) and re.fullmatch(r'-1|[0-9]{1,19}', count):
            count = int(count)
        else:
            raise ValueError('Invalid Midgard action count.')
        if count < -1 or count > 2**63 - 1:
            raise ValueError('Invalid Midgard action count.')
    meta = data.get('meta')
    if meta is None:
        if count is None or count == -1:
            raise ValueError('Unknown Midgard count requires pagination metadata.')
        return count, None, None
    if not isinstance(meta, dict):
        raise ValueError('Invalid Midgard pagination metadata.')
    tokens = []
    for name in ('nextPageToken', 'prevPageToken'):
        value = meta.get(name)
        if not isinstance(value, str) or (value and (not re.fullmatch(r'[0-9]{1,19}', value) or int(value) > 2**63 - 1)):
            raise ValueError('Invalid Midgard ' + name + '.')
        tokens.append(value or None)
    return count, tokens[0], tokens[1]


def discover(report, directory, mode="standard", *, opener=urlopen, max_requests=None, page_size=50):
    """Collect bounded Midgard pages and THORNode status. Failed pages stay unavailable.

    Page metadata identifies boundary events. Interior rows retain candidate identity.
    Native inbound and outbound transaction references stay on their own endpoints.
    """
    if mode not in ("standard", "deep"):
        raise ValueError("mode must be standard or deep")
    budget = max_requests if max_requests is not None else (12 if mode == "standard" else 40)
    if type(budget) is not int or not 1 <= budget <= 100:
        raise ValueError("max_requests must be an integer from 1 to 100")
    if type(page_size) is not int or not 1 <= page_size <= 50:
        raise ValueError("page_size must be an integer from 1 to 50")
    outdir = Path(directory)
    outdir.mkdir(parents=True, exist_ok=True)
    for name in ("sources", "evidence", "protocol_actions", "cross_chain_links"):
        if not isinstance(report.get(name), list):
            report[name] = []
    actions = report["protocol_actions"]
    queries = []
    for address in _get_subjects(report):
        queries.append(("midgard-actions", f"address={address}", MIDGARD + "/v2/actions?" + urlencode({"address": address, "limit": page_size, "offset": 0}), 0))
    txids = set()
    promising_txids = set()
    candidate_strength = {}
    for tx in report.get("transactions", []):
        if isinstance(tx, dict):
            for key in ("txid", "id"):
                value = tx.get(key)
                if isinstance(value, str) and HEX64.fullmatch(value):
                    value = value.lower().removeprefix('0x')
                    txids.add(value)
                    memo = str(tx.get('memo', '')).lower()
                    protocol_hint = bool(tx.get('protocol') == 'THORChain' or tx.get('thorchain') or
                                         memo.startswith(('swap:', 's:', '=:', 'refund:')))
                    candidate_strength[value] = max(candidate_strength.get(value, 0), 1 if protocol_hint else 0)
    for txid in sorted(txids):
        queries.append(("midgard-tx", "txid=" + txid, MIDGARD + "/v2/actions?" + urlencode({"txid": txid, "limit": page_size, "offset": 0}), 0))
    for txid in sorted(txids):
        queries.append(("thornode-status", "txid=" + txid, THORNODE + "/thorchain/tx/status/" + txid, 0))
    from http_replay import HTTPReplay
    replay = isinstance(opener, HTTPReplay)
    if replay:
        queries.extend(('midgard-recorded-page', 'recorded-page=' + url, url, 0)
                       for url in opener.protocol_action_pages(MIDGARD))
    queries += [("midgard-health", "health", MIDGARD + "/v2/health", 0),
                ("thornode-lastblock", "lastblock", THORNODE + "/thorchain/lastblock", 0),
                ("thornode-inbound-addresses", "inbound_addresses", THORNODE + "/thorchain/inbound_addresses", 0)]
    # Address queries are exhausted page by page until a short page, reported count,
    # budget, or configured depth bound. Remaining requests retain stable priority.
    # A transaction request must query the transaction, not use its hash as an address.
    if isinstance(report.get('subject'),str) and HEX64.fullmatch(report['subject']):
        subject_tx=report['subject']
        txids.add(subject_tx)
        queries=[q for q in queries if q[1] != 'address='+subject_tx]
        queries.insert(0,('midgard-tx','txid='+subject_tx,MIDGARD+'/v2/actions?'+urlencode({'txid':subject_tx,'limit':page_size,'offset':0}),0))
        queries.insert(1,('thornode-status','txid='+subject_tx,THORNODE+'/thorchain/tx/status/'+subject_tx,0))
    replay_txids = {value.lower().removeprefix('0x') for value in txids}
    replay_addresses = set(_get_subjects(report))
    # Reserve source health and exact transaction checks before address expansion.
    # Keep critical THORNode context first, then expand addresses before exact-tx lookups.
    # Stable ordering makes the same report and budget select the same work.
    priority = {"midgard-health": 0, "thornode-lastblock": 1, "thornode-inbound-addresses": 4,
                "midgard-actions": 3, "midgard-tx": 3,
                "thornode-status": 5}
    if replay:
        priority["midgard-recorded-page"] = 2
    subject_query = next((q[1] for q in queries if q[1] in ("address=" + str(report.get("subject")),
                                                            "txid=" + str(report.get("subject")))), None)
    def query_rank(query):
        if budget == 1 and query[1] == subject_query:
            return 0
        if query[0] == "thornode-status" and query[1].split("=", 1)[-1] in promising_txids:
            return 1
        return priority.get(query[0], 5)
    def queue_key(q):
        if q[0] == 'thornode-status' and q[1].split('=', 1)[-1].lower().removeprefix('0x') in promising_txids:
            return (2, 0, q[3], q[1])
        return (query_rank(q), 0 if q[1] == subject_query else 1,
                -candidate_strength.get(q[1].split('=', 1)[-1], 0) if q[0] == 'midgard-tx' else 0, q[3], q[1])
    queries.sort(key=queue_key)
    source_base = max([int(s['id'][6:]) for s in report['sources'] if re.fullmatch(r'THOR-S[0-9]+', s.get('id', ''))] or [0])
    failures = 0
    capped_pages = 0
    subject_lookup_completed = False
    queued = {(q[0], q[1], q[3]) for q in queries}
    exhausted = set()
    pagination = {}
    completed_queries = set()
    seen_urls = set()
    pagination_issues = []
    index = 0
    started=time.monotonic()
    max_seconds=120 if mode=='standard' else 300
    while queries and index < budget:
        if time.monotonic()-started>=max_seconds:break
        kind, query_key, url, offset = queries.pop(0)
        if (kind, query_key) in exhausted or url in seen_urls:
            continue
        seen_urls.add(url)
        source = {"origin": "RECORDED_HTTP" if replay else "LIVE" if opener is urlopen else "TEST_FIXTURE", "id": f"THOR-S{source_base + index + 1}", "url": url, "status": "unavailable", "retrieved_at": _now()}
        report["sources"].append(source)
        try:
            def count_attempt():
                nonlocal index
                if index >= budget:
                    raise RuntimeError("Request budget exhausted before retry.")
                index += 1
                source["id"] = f"THOR-S{source_base + index}"
            body, data, acquisition = _json_request(url, opener, on_attempt=count_attempt,
                max_attempts=1 if replay or kind in ('midgard-health', 'thornode-lastblock', 'thornode-inbound-addresses') else min(3, budget-index))
            source.update(acquisition)
            queued.discard((kind, query_key, offset))
            raw_name = f"thor-raw-{source_base + index:03d}.json"
            (outdir / raw_name).write_bytes(body)
            digest = hashlib.sha256(body).hexdigest()
            source.update(artifact=raw_name, sha256=digest, bytes=len(body))
            parsed_actions = []
            if kind in ("midgard-actions", "midgard-tx", "midgard-recorded-page"):
                count, next_token, prev_token = _action_page(data, page_size)
                state = pagination.setdefault(query_key, {'pages': 0, 'rows': 0, 'tokens': [],
                    'mode': 'token' if 'meta' in data else 'offset', 'stop_reason': None})
                state['pages'] += 1
                state['rows'] += len(data['actions'])
                state['total'] = count if count is not None and count >= 0 else None
                state['next_page_token'] = next_token
                page_keys = set()
                page_meta = data.get("meta") if isinstance(data.get("meta"), dict) else {}
                first_event = page_meta.get("prevPageToken")
                last_event = page_meta.get("nextPageToken")
                if not (isinstance(first_event, str) and first_event.isdigit() and
                        isinstance(last_event, str) and last_event.isdigit()):
                    first_event = last_event = None
                if len(data["actions"]) == 1 and first_event != last_event:
                    first_event = last_event = None
                request_token = parse_qs(urlsplit(url).query).get('nextPageToken', [None])[0]
                echoed_boundary = False
                if request_token is not None:
                    # An echoed cursor is not evidence of a new event identity.
                    if first_event == request_token:
                        first_event = None
                        echoed_boundary = True
                    if last_event == request_token:
                        last_event = None
                        echoed_boundary = True
                    if echoed_boundary:
                        pagination_issues.append(query_key + ': echoed boundary token; row identity unresolved')
                for action_index, row in enumerate(data["actions"]):
                    event_id = (first_event if action_index == 0 else
                                last_event if action_index == len(data["actions"]) - 1 else None)
                    parsed = _action(row, f"THOR-E{source_base + index}", query_key,
                                     offset, action_index, event_id=event_id)
                    if kind == 'midgard-recorded-page':
                        # The original query was not for this subject. Keep only exact endpoints.
                        endpoints = parsed['in'] + parsed['out']
                        if not any(str(endpoint.get('txID') or '').lower().removeprefix('0x') in replay_txids or
                                   endpoint.get('address') in replay_addresses for endpoint in endpoints):
                            continue
                    base_id = parsed["id"]
                    if base_id in page_keys:
                        # Neither row can establish a unique logical identity. Scope
                        # both to this observation rather than choosing the first row.
                        for prior in parsed_actions:
                            if prior['id'] == base_id:
                                prior['id'] = base_id + '-ambiguous-' + str(source_base + index) + '-first'
                                prior['identity_quality'] = 'ambiguous_page_observation'
                                prior['reconciliation_status'] = 'ambiguous'
                        parsed["id"] = base_id + "-ambiguous-" + str(source_base + index) + '-' + str(action_index)
                        parsed["identity_quality"] = "ambiguous_page_observation"
                        parsed["reconciliation_status"] = "ambiguous"
                    page_keys.add(base_id)
                    parsed_actions.append(parsed)
                    for inbound in parsed['in']:
                        inbound_id = inbound.get('txID')
                        if inbound_id:
                            promising_txids.add(inbound_id.lower().removeprefix("0x"))
                        if inbound_id:
                            item = ('thornode-status', 'txid='+inbound_id, THORNODE+'/thorchain/tx/status/'+inbound_id, 0)
                            key = (item[0], item[1], item[3])
                            if key not in queued:
                                queries.append(item)
                                queued.add(key)
                completed_queries.add(query_key)
                if query_key == subject_query:
                    subject_lookup_completed = True
                # Tokens refer to event boundaries. Do not combine token and offset.
                has_meta = 'meta' in data
                more = bool(data['actions']) and (bool(next_token) if has_meta else
                    count is not None and state['rows'] < count)
                if not has_meta and count is not None and count >= 0 and state['rows'] >= count:
                    more = False
                limit_pages = 3 if mode == 'standard' else 20
                if kind == 'midgard-recorded-page':
                    state['stop_reason'] = 'saved_page_only'
                elif not more:
                    state['stop_reason'] = 'source_window_exhausted'
                    exhausted.add((kind, query_key))
                elif has_meta and next_token in state['tokens']:
                    state['stop_reason'] = 'repeated_page_token'
                    pagination_issues.append(query_key + ': repeated page token')
                    exhausted.add((kind, query_key))
                elif state['pages'] >= limit_pages:
                    state['stop_reason'] = 'page_cap'
                    capped_pages += 1
                else:
                    if next_token:
                        state['tokens'].append(next_token)
                    field, value = query_key.split('=', 1)
                    params = {field: value, 'limit': page_size}
                    if has_meta:
                        params['nextPageToken'] = next_token
                    else:
                        params['offset'] = state['rows']
                    next_offset = offset + page_size
                    item = (kind, query_key, MIDGARD + '/v2/actions?' + urlencode(params), next_offset)
                    key = (kind, query_key, next_offset)
                    if key not in queued:
                        queries.append(item)
                        queued.add(key)
                queries.sort(key=queue_key)
            elif kind == "midgard-health":
                if not isinstance(data, (dict, list)):
                    raise ValueError("Invalid Midgard health response.")
            elif kind == "thornode-status":
                if not isinstance(data, dict) or not isinstance(data.get("tx"), dict):
                    raise ValueError("Invalid THORNode transaction-status envelope.")
                reported_id = data['tx'].get('id') or data['tx'].get('txID')
                if reported_id and str(reported_id).lower().removeprefix('0x') != query_key.split('=', 1)[1].lower().removeprefix('0x'):
                    raise ValueError('THORNode transaction identity differs from the query.')
                # Keep actual and planned outbound transactions distinct. Missing
                # planned outputs never imply completion.
                parsed_actions.append({"id": "thor-status-" + query_key.split("=", 1)[1].lower(),
                    "protocol": "THORChain", "operation": "transaction_status", "status": "unknown",
                    "in": [], "out": [], "evidence_ids": [f"THOR-E{source_base + index}"],
                    "thornode_status": {"tx": data["tx"],
                        "planned_out_txs": data.get("planned_out_txs") if isinstance(data.get("planned_out_txs"), list) else [],
                        "out_txs": data.get("out_txs") if isinstance(data.get("out_txs"), list) else [],
                        "stages": data.get("stages") if isinstance(data.get("stages"), dict) else {}}})
            elif kind == "thornode-inbound-addresses" and not isinstance(data, list):
                raise ValueError("Invalid THORNode inbound-address envelope.")
            elif kind == "thornode-lastblock" and not isinstance(data, list):
                raise ValueError("Invalid THORNode lastblock envelope.")
            # Health is source health only, never an action response.
            evidence = {"id": f"THOR-E{source_base + index}", "source_id": source["id"],
                        "kind": 'protocol_event' if kind in ('midgard-actions', 'midgard-tx', 'midgard-recorded-page', 'thornode-status') else 'onchain',
                        "semantic": {'subjects': [{'object': report.get('subject'), 'network': report.get('network')}],
                                     'verification': 'protocol_response',
                                     'limitations': ['Bounded protocol lookup context, not native settlement or economic-source proof.']},
                        "observation": f"THORChain {kind} response retained as raw evidence.",
                        "locator": (outdir / raw_name).resolve().as_uri(), "artifact_sha256": digest,
                        "observed_at": source['retrieved_at']}
            source["status"] = "ok"
            report["evidence"].append(evidence)
            reconcile_actions(actions, parsed_actions)
        except Exception as exc:
            failures += 1
            source["status"] = "unavailable"
            source['error'] = type(exc).__name__ + ': ' + str(exc)
            if getattr(exc, 'replay_status', None):
                source['replay_status'] = exc.replay_status
            if hasattr(exc, 'code'):
                source['http_status'] = exc.code
            if getattr(exc, 'headers', None):
                source['retry_after'] = exc.headers.get('Retry-After')
            if query_key in pagination:
                pagination[query_key]['stop_reason'] = 'source_failure'
    from protocol_evidence import action_links
    action_links(report)
    report.setdefault('limitations', []).append('THORChain discovery is bounded. Missing actions can reflect indexing delay, source failure or exhausted budget; no match is not proof of no swap. Native-chain outbounds and economic source need separate verification.')
    for state in pagination.values():
        if state['stop_reason'] is None:
            state['stop_reason'] = 'request_or_runtime_budget'
    report['protocol_coverage'] = {'requests':index,'budget':budget,'remaining_queries':len(queries),
        'pagination': pagination, 'pagination_issues': pagination_issues,
        'completed_action_queries': sorted(completed_queries),
        'failed_queries': failures, 'page_cap_reached': capped_pages,
        'mandatory_subject_lookup_completed': subject_lookup_completed,
        'status':'partial' if queries or failures or capped_pages or pagination_issues or (subject_query and not subject_lookup_completed) else 'bounded_source_window',
        'limitations': ['Request attempts include retries. Collection is a bounded index window, not a complete history.']}
    report['limitations'].append('THORChain coverage: ' + json.dumps(report['protocol_coverage'], sort_keys=True))
    return report


def _action_links(report):
    """Link exact inbound/outbound txid matches only; never infer amounts or vault paths."""
    transactions = report.get("transactions", [])
    known_nodes = {node.get("id") for node in report.get("nodes", []) if isinstance(node, dict)}
    links = report["cross_chain_links"]
    seen = {link.get("id") for link in links if isinstance(link, dict)}
    for action in report.get("protocol_actions", []):
        if not isinstance(action, dict):
            continue
        for side in ("in", "out"):
            for endpoint in action.get(side, []):
                txid = endpoint.get("txID") if isinstance(endpoint, dict) else None
                if not isinstance(txid, str):
                    continue
                for tx in transactions:
                    if not isinstance(tx, dict) or tx.get("txid", tx.get("id")) != txid:
                        continue
                    tx_node = tx.get("id", txid)
                    if tx_node != txid:
                        continue
                    if tx_node not in known_nodes:
                        continue
                    linkid = "thor-link-" + hashlib.sha256((action["id"] + side + txid).encode()).hexdigest()[:20]
                    if linkid in seen:
                        continue
                    links.append({"id": linkid, "from": tx_node, "to": action["id"],
                                  "protocol_action_id": action["id"], "relation": "observed",
                                  "operation": action.get("operation", "unknown"), "endpoint": side,
                                  "txid": txid, "evidence_ids": action.get("evidence_ids", [])})
                    seen.add(linkid)
