#!/usr/bin/env python3
"""Check report evidence links and conservative decision gates. No automated risk score."""
import argparse
import json
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

RISKS = {"LOW", "MEDIUM", "HIGH", "CRITICAL", "UNKNOWN"}
CONFIDENCE = {"LOW", "MEDIUM", "HIGH", "NOT_ASSESSABLE"}
GATES = {"adequate_scope", "current_sanctions", "relevant_flows_reviewed",
         "sof_sufficient", "no_unresolved_material_flags"}
SOURCE_STATUS = {"ok", "partial", "unavailable", "unsupported", "not_queried", "stale"}


def valid_time(value):
    if not isinstance(value, str):
        return False
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).tzinfo is not None
    except ValueError:
        return False


def path_continuity(edges):
    """Validate a declared same-asset path, not its attribution or economic ownership."""
    if not isinstance(edges, list) or not edges:
        return {"continuity": "unknown", "reason": "No path evidence."}
    previous = None
    boundaries = []
    for edge in edges:
        if not isinstance(edge, dict) or not all(edge.get(k) for k in ("txid", "from", "to", "chain", "asset", "time")):
            return {"continuity": "unknown", "reason": "An edge lacks identifiers or context."}
        if not valid_time(edge["time"]):
            return {"continuity": "unknown", "reason": "An edge lacks a timezone-aware timestamp."}
        if edge.get("confirmed") is not True:
            return {"continuity": "unknown", "reason": "An edge is not confirmed."}
        if previous:
            if datetime.fromisoformat(edge["time"].replace("Z", "+00:00")) < datetime.fromisoformat(previous["time"].replace("Z", "+00:00")):
                return {"continuity": "invalid", "reason": "The proposed source transfer occurs after its descendant."}
            if edge["chain"] != previous["chain"] or edge["asset"] != previous["asset"]:
                return {"continuity": "unknown", "reason": "A swap or bridge requires separate mapping evidence."}
            if previous["to"] != edge["from"]:
                return {"continuity": "invalid", "reason": "The path has disconnected edges."}
        # Check every edge, including the first. Defer the result so malformed
        # chronology/disconnection is still diagnosed across a pooled boundary.
        for key in ("source_boundary", "target_boundary"):
            if edge.get(key):
                boundaries.append(edge[key])
        previous = edge
    if boundaries:
        return {"continuity": "unknown", "reason": "A pooled service, bridge or other boundary interrupts fund provenance; observed transfers alone are insufficient.", "boundaries": boundaries}
    return {"continuity": "observed_edges_only", "reason": "Edges connect chronologically. Fund allocation and ownership still require review."}


def delivered_xrp_amount(transaction):
    """Extract an executed Payment's delivered amount, without falling back to Amount."""
    if not isinstance(transaction, dict):
        return None
    meta = transaction.get("meta", {})
    tx = transaction.get("tx_json", transaction)
    if not isinstance(meta, dict) or not isinstance(tx, dict):
        return None
    if transaction.get("validated") is not True or meta.get("TransactionResult") != "tesSUCCESS" or tx.get("TransactionType") != "Payment":
        return None
    amount = meta.get("delivered_amount")
    if isinstance(amount, str) and amount.isascii() and amount.isdigit():
        return {"asset": "XRP", "amount_raw": amount, "decimals": 6}
    if isinstance(amount, dict) and all(isinstance(amount.get(k), str) and amount[k] for k in ("currency", "issuer", "value")):
        try:
            number = Decimal(amount["value"])
            if number.is_finite() and number >= 0:
                return {"asset": amount["currency"], "issuer": amount["issuer"], "amount_decimal": amount["value"]}
        except InvalidOperation:
            pass
    return None


def validate(report):
    """Return errors rather than crashing on malformed nested input."""
    try:
        from jsonschema import Draft202012Validator
        schema = json.loads((Path(__file__).resolve().parents[1] / 'assets/report.schema.json').read_text())
        structural = [f'Schema {error.json_path}: {error.message}' for error in Draft202012Validator(schema).iter_errors(report)]
        from integrity import diagnostics
        return structural + _validate(report) + validate_extensions(report) + [
            issue['code'] + ' ' + issue['field'] + ': ' + issue['message']
            for issue in diagnostics(report) if issue['severity'] == 'ERROR']
    except ImportError:
        return ['Missing dependency jsonschema. Install requirements.txt before validation; validation was not performed.']
    except (TypeError, ValueError, KeyError, AttributeError, InvalidOperation, OverflowError):
        return ['Malformed nested report fields; expected identifiers, arrays and typed objects.']


def validate_extensions(report):
    errors = []
    evidence = {e.get('id') for e in report.get('evidence', [])}
    sources = {s.get('id') for s in report.get('sources', [])}
    for finding in report.get('attribution_findings', []):
        if not all(finding.get(k) for k in ('address','chain','category','label','source_id','retrieved_at','checked_at','precision','limitations')):
            errors.append('Attribution requires identifier, source, dates, precision and limitations.')
        if finding.get('verification') not in ('provider_claim','independently_verified','user_report','official_record'):
            errors.append('Attribution verification must distinguish provider, verified and user reports.')
        if finding.get('source_id') not in sources or not finding.get('evidence_ids') or any(e not in evidence for e in finding.get('evidence_ids', [])):
            errors.append('Attribution requires valid source and evidence references.')
        if not valid_time(finding.get('retrieved_at')) or not valid_time(finding.get('checked_at')):
            errors.append('Attribution timestamps must include a timezone.')
    from identity import canonical_address
    for row in report.get('attribution_findings', []):
        if row.get('canonical_identity') and row['canonical_identity'] != canonical_address(row['chain'], row['address']):
            errors.append('Attribution canonical identity disagrees with its network and address.')
        linked = {e.get('source_id') for e in report.get('evidence', []) if e.get('id') in row.get('evidence_ids', [])}
        if linked != {row.get('source_id')}:
            errors.append('Attribution evidence does not belong to its declared source.')
        if row.get('verification') == 'official_record' and (row.get('source_family') != 'OFAC-SDN' or row.get('source_id') != 'OFAC'):
            errors.append('Official attribution requires the implemented official source lineage.')
    if 'timeline_events' in report:
        from visual_analysis import enrich
        expected = enrich(report)
        if report['timeline_events'] != expected['timeline_events'] or report.get('timeline_method') != expected['timeline_method']:
            errors.append('Timeline events must match evidence-linked selection; rerun analysis before rendering.')
    for check in report.get('category_checks', {}).values():
        if check.get('status') == 'not_detected' and (not check.get('evidence_ids') or any(e not in evidence for e in check.get('evidence_ids', []))):
            errors.append('A negative category check requires evidence references.')
    from investigation_depth import validate_depth
    errors.extend(validate_depth(report))
    from cross_chain import validate_links
    errors.extend(validate_links(report))
    from identity import canonical_address, network_identity
    nodes = {n['id']: n for n in report.get('nodes', [])}
    identities = set()
    for node in nodes.values():
        if node.get('address') and node.get('chain'):
            try:
                identity = canonical_address(node['chain'], node['address'], node.get('chain_id'))
                if identity in identities:
                    errors.append('Duplicate canonical account identity: ' + identity)
                identities.add(identity)
                if node['id'].startswith('address:') and node['id'] != identity:
                    errors.append('Account ID disagrees with its blockchain identity.')
            except ValueError:
                errors.append('Invalid blockchain account identity.')
    for tx in report.get('transactions', []):
        for side in ('from', 'to'):
            node = nodes.get(tx.get(side), {})
            if node.get('chain') and tx.get('chain') and network_identity(node['chain']) != network_identity(tx['chain']):
                errors.append('Transaction endpoint has an incompatible blockchain identity.')
    partial = report.get('protocol_coverage', {}).get('status') == 'partial'
    partial = partial or report.get('counterparty_investigation', {}).get('collection_status') == 'partial'
    partial = partial or report.get('counterparty_investigation', {}).get('packet_adoption') == 'rejected'
    if partial:
        for name in ('address_assessment', 'transaction_assessment'):
            if report.get(name, {}).get('risk') == 'LOW':
                errors.append('Partial investigation cannot establish LOW risk.')
    for finding in report.get('findings', []):
        if finding.get('fund_continuity') == 'confirmed' and finding.get('unresolved_boundary'):
            errors.append('Risk finding cannot assert confirmed continuity across an unresolved boundary.')
        if finding.get('established') is True and finding.get('hop_count', 0) > 1 and not finding.get('tracing_method'):
            errors.append('Indirect risk requires a tracing method, not hop distance alone.')
    return errors


def _validate(report):
    errors = []
    if not isinstance(report, dict):
        return ["Report must be a JSON object."]
    if report.get("schema_version") != "1":
        errors.append("schema_version must be '1'.")
    for key in ("case_id", "scope", "summary", "stop_reason"):
        if not isinstance(report.get(key), str) or not report[key].strip():
            errors.append(f"{key} must be a nonempty string.")
    if not valid_time(report.get("reported_at")):
        errors.append("reported_at must include a timezone.")
    arrays = {}
    for key in ("sources", "evidence", "findings", "exposures", "limitations", "recommendations"):
        value = report.get(key)
        if not isinstance(value, list):
            errors.append(f"{key} must be an array.")
            value = []
        arrays[key] = value
    sources = {}
    for item in arrays["sources"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            errors.append("A source has no valid ID.")
            continue
        if item["id"] in sources:
            errors.append("Duplicate source ID: " + item["id"])
        sources[item["id"]] = item
        if item.get("status") not in SOURCE_STATUS:
            errors.append("Invalid source status: " + item["id"])
        if item.get("status") not in ("not_queried", "unsupported") and not valid_time(item.get("retrieved_at")):
            errors.append("Source retrieval time is missing: " + item["id"])
        if not item.get("url"):
            errors.append("Source URL or protected artifact URI is missing: " + item["id"])
    evidence = {}
    for item in arrays["evidence"]:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
            errors.append("An evidence item has no valid ID.")
            continue
        if item["id"] in evidence:
            errors.append("Duplicate evidence ID: " + item["id"])
        evidence[item["id"]] = item
        source = sources.get(item.get("source_id"))
        if source is None:
            errors.append("Evidence references an unknown source: " + item["id"])
        elif source.get("status") not in ("ok", "partial", "stale"):
            errors.append("Evidence cannot originate from an unavailable or unqueried source: " + item["id"])
        if item.get('observed_at') is not None and not valid_time(item['observed_at']):
            errors.append('Evidence observed_at must include a timezone: ' + item['id'])
        if not item.get("observation") or not item.get("locator"):
            errors.append("Evidence needs an observation and locator: " + item["id"])

    def check_links(item, label, required=False):
        links = item.get("evidence_ids")
        if not isinstance(links, list) or any(not isinstance(link, str) for link in links):
            errors.append(label + " needs an evidence_ids array of strings.")
        elif (required and not links) or any(link not in evidence for link in links):
            errors.append(label + " has missing or unknown evidence links.")

    for name, allowed in (
        ("sanctions", {"UNKNOWN", "identifier_match", "provider_attribution", "direct_exposure", "indirect_exposure", "counterparty_identifier_match", "no_match_in_checked_dataset"}),
        ("source_of_funds", {"substantiated", "partially_substantiated", "unsubstantiated", "not_assessed"}),
    ):
        item = report.get(name)
        if not isinstance(item, dict) or item.get("status") not in allowed:
            errors.append(name + " needs a valid status.")
            continue
        check_links(item, name, required=item["status"] not in {"UNKNOWN", "unsubstantiated", "not_assessed"})

    for name in ("address_assessment", "transaction_assessment"):
        item = report.get(name)
        if not isinstance(item, dict):
            errors.append(name + " must be an object.")
            continue
        risk = item.get("risk")
        if risk not in RISKS or item.get("confidence") not in CONFIDENCE:
            errors.append(name + " has an invalid risk or confidence.")
        if type(item.get("assessed")) is not bool:
            errors.append(name + " needs an assessed boolean.")
        if item.get("assessed") is False and (risk != "UNKNOWN" or item.get("confidence") != "NOT_ASSESSABLE"):
            errors.append(name + " is outside scope and must remain UNKNOWN/NOT_ASSESSABLE.")
        if not item.get("rationale"):
            errors.append(name + " needs a rationale.")
        check_links(item, name, required=risk in {"LOW", "MEDIUM", "HIGH", "CRITICAL"})
        gates = item.get("gates", {})
        if not isinstance(gates, dict) or set(gates) != GATES or any(value is not None and type(value) is not bool for value in gates.values()):
            errors.append(name + " needs the five boolean/null decision gates.")
        elif risk == "LOW" and not all(value is True for value in gates.values()):
            errors.append(name + " cannot be LOW with incomplete decision gates.")
        if risk in {"LOW", "MEDIUM", "HIGH", "CRITICAL"} and item.get("confidence") == "NOT_ASSESSABLE":
            errors.append(name + " has a risk finding without assessable confidence.")
    for item in arrays["findings"]:
        if not isinstance(item, dict):
            errors.append("A finding must be an object.")
            continue
        if item.get("epistemic") not in {"fact", "probable", "hypothesis"} or not item.get("statement"):
            errors.append("A finding needs an epistemic category and statement.")
        check_links(item, "Finding", required=True)
    for item in arrays["exposures"]:
        if not isinstance(item, dict):
            errors.append("An exposure must be an object.")
            continue
        check_links(item, "Exposure", required=True)
        if item.get("relation") not in {"direct", "indirect", "association"}:
            errors.append("An exposure has an invalid relation.")
        if item.get("continuity") not in {"confirmed", "probable", "unknown"}:
            errors.append("An exposure has an invalid continuity.")
        if item.get("service_boundary") and item.get("continuity") == "confirmed":
            # Explicit supporting evidence is required, not an automatic prohibition on lawful records.
            records = item.get("boundary_evidence_ids", [])
            if not isinstance(records, list) or not records or any(not isinstance(e, str) or e not in evidence for e in records):
                errors.append("Confirmed continuity across a service needs boundary evidence.")
        value = item.get("attributable_amount")
        if value is not None:
            try:
                if not isinstance(value, str) or not Decimal(value).is_finite() or Decimal(value) < 0:
                    raise InvalidOperation
            except (InvalidOperation, ValueError):
                errors.append("Attributable amounts must be nonnegative decimal strings or null.")
            if item.get("continuity") == "unknown":
                errors.append("Unknown continuity cannot support an attributable amount.")
    if not arrays["recommendations"]:
        errors.append("At least one recommendation is required.")
    from consistency import check_consistency
    from report_security import check_secrets
    errors.extend(check_consistency(report, sources, evidence))
    errors.extend(check_secrets(report))
    return errors


def validation_issues(report):
    from integrity import diagnostics
    try:
        issues = diagnostics(report)
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
        issues = [{'severity': 'ERROR', 'code': 'STRUCTURE_INVALID', 'field': '$',
                   'evidence_ids': [], 'message': 'Malformed structured investigation fields.'}]
    messages = {i['code'] + ' ' + i['field'] + ': ' + i['message'] for i in issues}
    issues.extend({'severity': 'ERROR', 'code': 'REPORT_INVALID', 'field': '$',
                   'evidence_ids': [], 'message': error} for error in validate(report) if error not in messages)
    if not issues:
        issues.append({'severity': 'INFO', 'code': 'VALIDATED', 'field': '$',
                       'evidence_ids': [], 'message': 'Declared evidence and scope checks passed. This is not factual certification.'})
    return issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["validate", "path", "xrp-payment"])
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        payload = json.loads(args.file.read_text())
        if args.command == "validate":
            errors = validate(payload)
            print(json.dumps({"valid": not errors, "errors": errors,
                              "issues": validation_issues(payload),
                              "scope": "Evidence integrity, declared scope and decision gates. No factual certification."}, ensure_ascii=False, indent=2))
            return 1 if errors else 0
        result = path_continuity(payload) if args.command == "path" else delivered_xrp_amount(payload)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
