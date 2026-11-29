"""Semantic checks for optional visual datasets in the existing v1 report."""
import re
from decimal import Decimal, InvalidOperation, localcontext
from datetime import datetime


def check_consistency(report, sources, evidence):
    errors = []
    def fail(message):
        errors.append(message)
    def linked(item, label):
        refs = item.get('evidence_ids')
        if not isinstance(refs, list) or not refs or any(not isinstance(r, str) or r not in evidence for r in refs):
            fail(label + ': missing or unknown evidence IDs.')
        sid = item.get('source_id')
        if not isinstance(sid, str) or sid not in sources:
            fail(label + ': missing source_id.')
        elif sources[sid].get('status') not in ('ok', 'partial', 'stale'):
            fail(label + ': unavailable source.')
        elif isinstance(refs, list) and not any(evidence.get(r, {}).get('source_id') == sid for r in refs if isinstance(r, str)):
            fail(label + ': source disagrees with evidence.')
    def index(name):
        values = report.get(name, [])
        if not isinstance(values, list):
            fail(name + ' must be an array.')
            return {}
        result = {}
        for item in values:
            if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not item['id']:
                fail(name + ': missing ID.')
                continue
            if item['id'] in result:
                fail(name + ': duplicate ID ' + item['id'])
            result[item['id']] = item
        return result
    def timestamp(value):
        try:
            return isinstance(value, str) and datetime.fromisoformat(value.replace('Z', '+00:00')).tzinfo is not None
        except ValueError:
            return False
    sanctions = report.get('sanctions', {})
    if isinstance(sanctions, dict) and sanctions.get('status') != 'UNKNOWN':
        if not sanctions.get('regimes_checked') or not timestamp(sanctions.get('list_as_of')):
            fail('Sanctions conclusion needs a regime and dated dataset/check.')
        refs = sanctions.get('evidence_ids', [])
        if not isinstance(refs, list) or not any(evidence.get(r, {}).get('kind') == 'screening' for r in refs if isinstance(r, str)):
            fail('Sanctions conclusion needs screening evidence with a source.')
    if isinstance(sanctions, dict) and timestamp(sanctions.get('list_as_of')) and timestamp(report.get('reported_at')):
        age = (datetime.fromisoformat(report['reported_at'].replace('Z','+00:00')) - datetime.fromisoformat(sanctions['list_as_of'].replace('Z','+00:00'))).total_seconds()
        if age < 0:
            fail('Sanctions dataset date cannot be after the report date.')
        if any(report.get(name, {}).get('risk') == 'LOW' for name in ('address_assessment','transaction_assessment')):
            # Explicit conservative freshness policy, not a universal legal rule.
            if age > 7 * 86400 or sanctions.get('freshness') == 'unverified_local_snapshot':
                fail('LOW cannot rely on stale (>7 days) or freshness-unverified sanctions data.')
    nodes, txs, flows = index('nodes'), index('transactions'), index('flows')
    for node in nodes.values():
        if node.get('risk', 'UNKNOWN') not in ('LOW','MEDIUM','HIGH','CRITICAL','UNKNOWN'):
            fail('Invalid node risk.')
    for item in report.get('evidence', []):
        if item.get('kind') == 'onchain' and item.get('artifact_sha256'):
            source = sources.get(item.get('source_id'), {})
            if source.get('sha256') != item['artifact_sha256']:
                fail('Evidence artifact hash disagrees with source.')
        for sid in item.get('supporting_source_ids', []):
            if sid not in sources or sources[sid].get('status') not in ('ok','partial'):
                fail('Unknown/unavailable supporting observation source.')
    for ident, node in nodes.items():
        if node.get('kind') in ('cex', 'bridge', 'service', 'contract') or node.get('risk') in ('HIGH', 'CRITICAL'):
            linked(node, 'Attributed node ' + ident)
    assets = {}
    for name, items in [('Transaction', txs), ('Flow', flows)]:
        for ident, item in items.items():
            label = name + ' ' + ident
            linked(item, label)
            for key in ('from', 'to'):
                if item.get(key) not in nodes:
                    fail(label + ': unknown node ' + key)
            if name == 'Transaction' and (not isinstance(item.get('txid'), str) or not item['txid'].strip()):
                fail(label + ': txid required.')
            if not timestamp(item.get('time')):
                fail(label + ': timezone-aware time required.')
            for sid in item.get('supporting_source_ids', []):
                if sid not in sources or sources[sid].get('status') not in ('ok','partial'):
                    fail(label + ': unknown/unavailable supporting source.')
            if item.get('confirmed') is not True:
                fail(label + ': unconfirmed/failed transfer cannot be in the executed dataset.')
            if not item.get('chain') or not item.get('asset'):
                fail(label + ': chain and canonical asset required.')
            semantic = item.get('edge_semantics')
            if semantic in ('utxo_input','utxo_output'):
                txnode = item.get('to') if semantic == 'utxo_input' else item.get('from')
                if nodes.get(txnode, {}).get('kind') != 'transaction':
                    fail(label + ': BTC UTXO edge needs a transaction node, not inferred pairwise allocation.')
            # Exact raw units only; symbols are not a token identity.
            raw, dec = item.get('amount_raw'), item.get('decimals')
            if not isinstance(raw, str) or not re.fullmatch(r'[0-9]{1,160}', raw) or (dec is not None and (type(dec) is not int or not 0 <= dec <= 36)):
                fail(label + ': integer amount_raw string and decimals 0..36 required.')
            else:
                asset_key = (item.get('chain'), item.get('asset'))
                if dec is not None and asset_key in assets and assets[asset_key] is not None and assets[asset_key] != dec:
                    fail(label + ': inconsistent asset decimals.')
                assets[asset_key] = dec
                if dec is None and 'amount_decimal' in item:
                    fail(label + ': unknown precision cannot support a decimal amount.')
                if dec is not None and 'amount_decimal' in item:
                    try:
                        with localcontext() as context:
                            context.prec = max(80, len(raw) + dec + 1)
                            if Decimal(item['amount_decimal']) != Decimal(raw).scaleb(-dec):
                                fail(label + ': display amount disagrees with raw units.')
                    except (InvalidOperation, TypeError, ValueError):
                        fail(label + ': invalid decimal amount.')
            if name == 'Flow':
                tx = txs.get(item.get('transaction_id'))
                if tx is None:
                    fail(label + ': unknown transaction_id.')
                else:
                    for key in ('from', 'to', 'chain', 'asset', 'amount_raw', 'decimals', 'time', 'confirmed', 'source_id'):
                        if item.get(key) != tx.get(key):
                            fail(label + ': disagrees with transaction ' + key)
                if item.get('relation') not in ('onchain', 'indirect', 'hypothesis', 'unknown'):
                    fail(label + ': invalid relation.')
                if item.get('relation') == 'onchain' and item.get('confirmed') is not True:
                    fail(label + ': onchain transfer must be confirmed.')
                boundary = item.get('service_boundary') or any(nodes.get(item.get(k), {}).get('kind') in ('cex', 'bridge', 'service') for k in ('from', 'to'))
                if boundary and item.get('fund_continuity') == 'confirmed':
                    records = item.get('boundary_evidence_ids', [])
                    if not isinstance(records, list) or not records or not any(evidence.get(e, {}).get('kind') == 'document' for e in records if isinstance(e, str)):
                        fail(label + ': boundary cannot establish provenance without mapping/ledger documents.')
    # Resolve references throughout the report, including optional nested objects.
    def walk(value):
        if isinstance(value, dict):
            for key, val in value.items():
                if key == 'presentation':
                    continue  # Translation keys are display strings, not report references.
                if key.endswith('evidence_ids'):
                    if not isinstance(val, list) or any(not isinstance(r, str) or r not in evidence for r in val):
                        fail('Unknown evidence reference in ' + key)
                if key in ('node_ids', 'transaction_ids', 'finding_ids'):
                    target = {'node_ids': nodes, 'transaction_ids': txs, 'finding_ids': findings}[key]
                    if not isinstance(val, list) or any(not isinstance(r, str) or r not in target for r in val):
                        fail('Dangling reference in ' + key)
                walk(val)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    findings = index('findings')
    walk(report)
    for item in findings.values():
        if item.get('category') is not None and item['category'] not in ('sanctions','fraud','stolen_funds','mixers','high_risk_services','patterns','unknown_sources'):
            fail('Invalid finding risk category.')
        if item.get('severity') is not None and item['severity'] not in ('info', 'MEDIUM', 'HIGH', 'CRITICAL'):
            fail('Invalid finding severity.')
        if item.get('epistemic') != 'fact' and item.get('established') is True:
            fail('An unconfirmed finding cannot be established.')
    for name in ('address_assessment', 'transaction_assessment'):
        assessment = report.get(name, {})
        if not isinstance(assessment, dict):
            continue
        if assessment.get('risk') == 'LOW':
            if any(f.get('severity') in ('MEDIUM', 'HIGH', 'CRITICAL') and f.get('resolved') is not True and f.get('assessment', name) == name for f in findings.values()):
                fail(name + ': LOW conflicts with unresolved risk findings.')
            if isinstance(sanctions, dict) and sanctions.get('status') != 'no_match_in_checked_dataset':
                fail(name + ': LOW requires resolved current sanctions coverage, not a match/unknown alert.')
            if report.get('source_of_funds', {}).get('status') != 'substantiated':
                fail(name + ': LOW requires substantiated economic source within scope.')
            if not any(evidence.get(e, {}).get('kind') == 'document' for e in assessment.get('evidence_ids', [])):
                fail(name + ': LOW requires economic-document evidence, not only chain/no-match data.')
        if assessment.get('risk') == 'LOW':
            for gate in ('current_sanctions', 'adequate_scope', 'relevant_flows_reviewed', 'sof_sufficient', 'no_unresolved_material_flags'):
                gate_refs = assessment.get('gate_evidence_ids', {}).get(gate, []) if isinstance(assessment.get('gate_evidence_ids', {}), dict) else []
                # Existing v1 reports use assessment evidence as their shared support.
                if gate_refs and (not isinstance(gate_refs, list) or any(not isinstance(e, str) or e not in evidence for e in gate_refs)):
                    fail(name + ': invalid gate evidence.')
        if assessment.get('risk') == 'MEDIUM':
            if not any(set(f.get('evidence_ids', [])) & set(assessment.get('evidence_ids', [])) for f in findings.values()):
                fail(name + ': MEDIUM requires a supported relevant risk finding.')
        if assessment.get('risk') in ('HIGH', 'CRITICAL'):
            refs = assessment.get('evidence_ids', [])
            if not any(f.get('epistemic') == 'fact' and set(f.get('evidence_ids', [])) & set(refs if isinstance(refs, list) else []) for f in findings.values()):
                fail(name + ': elevated risk needs a supported factual finding.')
    return errors
