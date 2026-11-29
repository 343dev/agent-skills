"""Shared projection and validation for protocol-specific cross-chain evidence."""


def graph_projection(report):
    """Return display-only protocol actions and cross-chain links as separate arrays."""
    return {"protocol_actions": report.get("protocol_actions", []),
            "cross_chain_links": report.get("cross_chain_links", [])}


def validate_links(report):
    """Return errors. Exact protocol evidence can be observed; inferred matches cannot."""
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
    evidence = {e.get('id') for e in report.get('evidence', [])}
    action_index = {a.get('id'): a for a in actions if isinstance(a, dict)}
    for action in actions:
        if not isinstance(action, dict):continue
        refs=action.get('evidence_ids', [])
        if not refs or any(e not in evidence for e in refs):
            errors.append('Protocol actions require valid evidence provenance.')
        for side in ('in','out'):
            for endpoint in action.get(side, []):
                for coin in endpoint.get('coins', []):
                    raw=coin.get('amount_raw')
                    if raw is not None and (not isinstance(raw,str) or not raw.isascii() or not raw.isdigit()):
                        errors.append('Protocol amounts must be exact nonnegative integer strings.')
                    if coin.get('decimals') != 8:
                        errors.append('Protocol coin amounts require explicit 1e8 units.')
    logical_ids = set()
    for action in actions:
        if not isinstance(action, dict):
            continue
        if action.get('identity_quality') in ('stable', 'protocol_event'):
            key = action.get('id')
            if key in logical_ids:
                errors.append('Duplicate logical protocol action.')
            logical_ids.add(key)
        if action.get('state_conflicts') and action.get('reconciliation_status') != 'conflicting':
            errors.append('Conflicting protocol statuses must remain explicit.')
    for link in links:
        if not isinstance(link,dict):continue
        action=action_index.get(link.get('protocol_action_id'))
        refs=link.get('evidence_ids', [])
        if not action or not refs or any(e not in evidence for e in refs):
            errors.append('Cross-chain links require an action and valid evidence provenance.')
        if link.get('endpoint') in ('in','out') and action:
            endpoints=action.get(link['endpoint'], [])
            if not any(e.get('address')==link.get('address') and e.get('txID')==link.get('txid') for e in endpoints):
                errors.append('Cross-chain link must match an exact protocol endpoint.')
            if link.get('chain') and link.get('address'):
                from identity import canonical_address
                try:
                    expected = canonical_address(link['chain'], link['address'])
                    actual = link['from'] if link['endpoint'] == 'in' else link['to']
                    if actual != expected and not actual.startswith('unresolved-address:'):
                        errors.append('Protocol endpoint has an incompatible account identity.')
                except ValueError:
                    pass  # Unresolved protocol syntax remains an explicit limitation.
            if action.get('reconciliation_status') == 'ambiguous' and link.get('relation') == 'observed':
                errors.append('Ambiguous action identity cannot establish an observed protocol link.')
            if action.get('state_conflicts') and link.get('relation') == 'observed':
                errors.append('Conflicting execution states cannot establish an observed protocol link.')
            if not link.get('txid') and link.get('relation')=='observed':
                errors.append('A pending outbound cannot be an observed completed transfer.')
    return errors
