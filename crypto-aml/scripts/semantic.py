"""Explicit compatibility rules for structured observations. No text inference."""
from identity import canonical_address, network_identity

COMPATIBILITY = {
    'address_sanctions': {'screening'},
    'address_risk': {'screening', 'provider_intelligence', 'onchain', 'document'},
    'transaction': {'onchain', 'document'},
    'transaction_history': {'history_analysis', 'onchain'},
    'source_of_funds': {'fund_provenance', 'document'},
    'cross_chain': {'protocol_event', 'onchain'},
}


def diagnostics(report):
    issues = []
    def add(code, path, message, ids=()):
        issues.append(dict(severity='ERROR', code=code, field=path,
                           evidence_ids=list(ids), message=message))
    if not report.get('investigation'):
        return issues  # Reading legacy data is not publication approval.
    checks = report.get('checks', {})
    evidence = {e['id']: e for e in report.get('evidence', [])}
    sources = {s['id']: s for s in report.get('sources', [])}
    subject, network = report.get('subject'), report.get('network')
    address = report['investigation'].get('object_type') == 'address'

    def same(a, net_a, b, net_b):
        try:
            if address:
                return canonical_address(net_a, a) == canonical_address(net_b, b)
            return network_identity(net_a) == network_identity(net_b) and a == b
        except (ValueError, TypeError):
            return False

    def relevant(item, obj, net):
        semantic = item.get('semantic', {})
        return any(same(s.get('object'), s.get('network'), obj, net)
                   for s in semantic.get('subjects', []))

    for kind, check in checks.items():
        path = 'checks.' + kind
        status = check.get('status')
        ids = check.get('evidence_ids', [])
        rows = [evidence[e] for e in ids if e in evidence]
        if check.get('scope') != kind:
            add('CHECK_SCOPE', path + '.scope', 'Check scope must identify its procedure.')
        if not same(check.get('object'), check.get('network'), subject, network):
            # A counterparty check must be a separate scoped investigation, not the subject check.
            add('CHECK_SUBJECT', path + '.object', 'Subject check differs from the requested object or network.', ids)
        if status == 'NOT_PERFORMED' and (check.get('results') or check.get('coverage')):
            add('CHECK_NOT_PERFORMED', path, 'An unperformed procedure cannot contain results or coverage.')
        if status not in ('COMPLETED', 'PARTIAL'):
            continue
        compatible = [e for e in rows if e.get('kind') in COMPATIBILITY.get(kind, set())]
        if not compatible:
            add('EVIDENCE_INCOMPATIBLE', path + '.evidence_ids', 'Evidence does not support this procedure type.', ids)
        for item in rows:
            if item.get('semantic') is not None and not relevant(item, check.get('object'), check.get('network')):
                add('EVIDENCE_SUBJECT', path + '.evidence_ids', 'Evidence does not cover the checked subject and network.', [item['id']])
            if item.get('source_id') not in check.get('source_ids', []):
                add('CHECK_LINEAGE', path + '.source_ids', 'Check omits the acquisition source of its evidence.', [item['id']])
        if kind == 'source_of_funds':
            procedure = check.get('procedure', {})
            if not procedure.get('method') or not procedure.get('reviewed_items') or not check.get('results'):
                add('SOF_PROCEDURE', path, 'Source review requires method, reviewed items and an explicit result, including UNKNOWN.')
            unknown_chain_research = 'UNKNOWN' in check.get('results', [])
            for item in compatible:
                sem = item.get('semantic', {})
                verification = sem.get('verification')
                valid_economic = verification in ('verified_document', 'verified_provenance')
                valid_chain_research = (unknown_chain_research and item.get('kind') == 'fund_provenance' and
                                        verification == 'observed_chain_provenance')
                if item.get('source_id') == 'OFAC' or not relevant(item, subject, network) or not (valid_economic or valid_chain_research):
                    add('SOF_PROVENANCE', path + '.evidence_ids', 'Source evidence must be verified provenance, or an observed chain response for an explicit UNKNOWN result.', [item['id']])
        if kind == 'transaction_history':
            if not check.get('procedure', {}).get('method') or (status == 'COMPLETED' and not check.get('coverage')):
                add('HISTORY_PROCEDURE', path, 'History analysis requires an analysis method and bounded coverage.')
        if kind == 'cross_chain' and status == 'COMPLETED':
            links = report.get('cross_chain_links', [])
            if not links or not any(e.get('kind') == 'protocol_event' for e in rows) or not any(e.get('kind') == 'onchain' for e in rows):
                add('TRACING_INCOMPLETE', path, 'Completed tracing requires protocol mappings and blockchain observations within the declared route.')
            if not check.get('coverage', {}).get('route_complete') or not check.get('procedure', {}).get('method'):
                add('TRACING_INCOMPLETE', path, 'A protocol action or transaction hash does not establish a complete route.')

    sanctions = report.get('sanctions', {})
    status = sanctions.get('status')
    screening = checks.get('address_sanctions', {})
    if screening.get('status') in ('COMPLETED', 'PARTIAL'):
        if address:
            if not any(same(obj, network, subject, network) for obj in sanctions.get('checked_objects', [])):
                add('SANCTIONS_SUBJECT', 'sanctions.checked_objects', 'The checked dataset does not include the requested address.')
            declared = screening.get('coverage', {}).get('identifiers', [])
            if set(declared) != set(sanctions.get('checked_objects', [])):
                add('SANCTIONS_COVERAGE', 'checks.address_sanctions.coverage', 'Execution coverage differs from the screening result.')

        def regime_family(value):
            label = str(value).casefold()
            if 'ofac' in label or label in ('us', 'u.s.', 'united states'):
                return 'OFAC'
            if 'european union' in label or label == 'eu' or ' eu ' in f' {label} ':
                return 'EU'
            if label in ('uk', 'u.k.', 'united kingdom') or 'ofsi' in label or 'uk sanctions' in label:
                return 'UK'
            return label.strip()

        regimes = sanctions.get('regimes_checked', [])
        run_regimes = screening.get('coverage', {}).get('regimes', [])
        screening_rows = [evidence[e] for e in sanctions.get('evidence_ids', []) if e in evidence
                          and evidence[e].get('kind') == 'screening']
        check_evidence_ids = set(screening.get('evidence_ids', []))
        if any(item.get('id') not in check_evidence_ids for item in screening_rows):
            add('SANCTIONS_REGIME_EXECUTION', 'sanctions.evidence_ids',
                'Sanctions evidence must also be linked to the executed screening check.',
                sanctions.get('evidence_ids', []))
        # Regime support comes from a known source identity and its official endpoint.
        official_sources = {
            ('OFAC', 'https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.XML'): 'OFAC',
        }
        supported = set()
        for item in screening_rows:
            source = sources.get(item.get('source_id'), {})
            family = official_sources.get((str(item.get('source_id', '')).upper(), source.get('url')))
            if family:
                supported.add(family)
            declared_by_item = (item.get('semantic') or {}).get('regimes', [])
            if family and any(regime_family(regime) != family for regime in declared_by_item):
                add('SANCTIONS_REGIME_EVIDENCE', 'sanctions.evidence_ids',
                    'Screening evidence cannot claim a regime outside its official source.', [item['id']])
        if any(regime_family(regime) not in supported for regime in regimes):
            add('SANCTIONS_REGIME_EVIDENCE', 'sanctions.regimes_checked',
                'Every declared regime must be supported by screening evidence from that regime.',
                sanctions.get('evidence_ids', []))
        if {regime_family(regime) for regime in regimes} != {regime_family(regime) for regime in run_regimes}:
            add('SANCTIONS_REGIME_COVERAGE', 'checks.address_sanctions.coverage.regimes',
                'Execution regime coverage must match the declared screening regimes.',
                sanctions.get('evidence_ids', []))
    if status not in ('UNKNOWN', None) and not sanctions.get('regimes_checked'):
        add('SANCTIONS_REGIME_REQUIRED', 'sanctions.regimes_checked',
            'A non-UNKNOWN sanctions result requires at least one declared regime.', sanctions.get('evidence_ids', []))
    if status not in ('UNKNOWN', None) and screening.get('status') not in ('COMPLETED', 'PARTIAL'):
        add('SANCTIONS_EXECUTION', 'sanctions.status', 'A screening result requires a successful or explicitly partial procedure.')
    matches = sanctions.get('matches', [])
    positive = {'identifier_match', 'counterparty_identifier_match'}
    if status in positive:
        if not matches:
            add('SANCTIONS_MATCH_REQUIRED', 'sanctions.matches', 'A positive identifier result requires concrete sanctions records.')
        for i, match in enumerate(matches):
            path = f'sanctions.matches[{i}]'
            if not match.get('entity_uid') or not match.get('address') or not match.get('official_record'):
                add('SANCTIONS_RECORD', path, 'A positive result requires the original official record and entity identifier.')
            obj = match.get('checked_address')
            if not any(same(obj, network, checked, network) for checked in sanctions.get('checked_objects', [])):
                add('SANCTIONS_MATCH_SUBJECT', path, 'The matched identifier was not recorded as checked.')
            if status == 'identifier_match' and not any(same(m.get('checked_address'), network, subject, network) for m in matches):
                add('SANCTIONS_MATCH_SUBJECT', 'sanctions.status', 'A counterparty match cannot be a subject identifier match.')
            from collect import normalized_address
            if normalized_address(str(match.get('address', ''))) != normalized_address(str(obj or '')):
                add('SANCTIONS_MATCH_SUBJECT', path, 'The official identifier differs from the checked identifier.')
            from sanctions_identity import currency_network
            net = currency_network(match)
            applicability = match.get('network_applicability')
            actual_net = network_identity(match.get('checked_network', network))
            if match.get('checked_network') and actual_net != network_identity(network):
                if not any(n.get('address') == obj and network_identity(n.get('chain')) == actual_net
                           for n in report.get('nodes', []) if n.get('chain')):
                    add('SANCTIONS_NETWORK', path, 'A separate checked network needs an observed address in that network.')
            if applicability not in ('exact_network_match', 'cross_network_identifier_match', 'unknown_applicability', 'invalid_format'):
                add('SANCTIONS_NETWORK', path, 'Network applicability must be explicit.')
            elif (applicability == 'exact_network_match' and net != actual_net) or (applicability == 'cross_network_identifier_match' and (net is None or net == actual_net)):
                add('SANCTIONS_NETWORK', path, 'Declared network applicability conflicts with the official currency annotation.')
            original = match.get('official_record') or {}
            if not isinstance(original, dict):
                original = {}
            if any(original.get(k) != match.get(k) for k in ('address', 'entity_uid', 'currency_annotation')):
                add('OBSERVATION_CHANGED', path, 'The original sanctions observation must remain unchanged.')
            linked = [evidence[e] for e in sanctions.get('evidence_ids', []) if e in evidence]
            if not any(match in e.get('matches', []) for e in linked):
                add('SANCTIONS_MATCH_EVIDENCE', path, 'The sanctions record must exist in the referenced screening observation.')
    for i, item in enumerate(report.get('evidence', [])):
        sem = item.get('semantic')
        if sem is not None:
            if not sem.get('subjects') or not sem.get('verification') or not sem.get('limitations'):
                add('EVIDENCE_CONTEXT', f'evidence[{i}].semantic', 'Structured evidence requires subject, network, verification and limitations.')
            source = sources.get(item.get('source_id'), {})
            if item.get('artifact_sha256') and source.get('sha256') != item['artifact_sha256']:
                add('EVIDENCE_DIGEST', f'evidence[{i}].artifact_sha256', 'Evidence digest differs from its source response.')
        if (sem or {}).get('verification') == 'observed_chain_provenance':
            parents = item.get('supporting_evidence_ids', [])
            if (item.get('kind') != 'fund_provenance' or not parents or item.get('id') in parents or
                    any(parent not in evidence or evidence[parent].get('kind') != 'onchain' or
                        evidence[parent].get('source_id') != item.get('source_id') or
                        evidence[parent].get('artifact_sha256') != item.get('artifact_sha256')
                        for parent in parents)):
                add('SOF_LINEAGE', f'evidence[{i}].supporting_evidence_ids',
                    'Chain research requires original on-chain evidence from the same source response.')
        if item.get('origin') == 'RECORDED_HTTP' and item.get('verification') == 'LIVE_VERIFIED':
            add('REPLAY_NOT_LIVE', f'evidence[{i}].verification', 'Recorded HTTP is not a new live verification.')
    for i, comparison in enumerate(report.get('document_comparisons', [])):
        refs = comparison.get('evidence_ids', [])
        receipt = (report.get('receipt_source_research') or {}).get('receipt_event_id')
        if (not receipt or comparison.get('receipt_event_id') != receipt or not refs or
                not any(t['id'] == receipt and t.get('confirmed') is True for t in report.get('transactions', [])) or
                any(evidence.get(eid, {}).get('origin') != 'USER_DOCUMENT' for eid in refs)):
            add('DOCUMENT_RECEIPT', f'document_comparisons[{i}]', 'Local document comparisons require an exact confirmed receipt and user document evidence.')
    if status == 'no_match_in_checked_dataset' and matches:
        add('SANCTIONS_RESULT', 'sanctions.status', 'A negative screening cannot contain positive matches.')
    sof = report.get('source_of_funds', {})
    sof_check = checks.get('source_of_funds', {})
    if sof.get('status') in ('substantiated', 'partially_substantiated'):
        if sof_check.get('status') not in ('COMPLETED', 'PARTIAL'):
            add('SOF_STATUS', 'source_of_funds.status', 'An economic-source conclusion requires a recorded procedure.')
        if not set(sof.get('evidence_ids', [])) & set(sof_check.get('evidence_ids', [])):
            add('SOF_STATUS', 'source_of_funds.evidence_ids', 'Economic-source result must use the reviewed evidence.')
    if sof_check.get('status') == 'COMPLETED' and sof.get('status') == 'not_assessed':
        add('SOF_STATUS', 'source_of_funds.status', 'A completed procedure must state its result. Use unsubstantiated for an unknown source.')
    if sof_check.get('status') in ('PARTIAL', 'FAILED') and not (sof.get('limitations') or sof_check.get('limitations')):
        add('SOF_LIMITATIONS', 'source_of_funds.limitations', 'Incomplete source review requires visible limitations.')

    for i, finding in enumerate(report.get('findings', [])):
        rows = [evidence[e] for e in finding.get('evidence_ids', []) if e in evidence]
        category = finding.get('category')
        allowed = {'screening', 'provider_intelligence', 'onchain', 'document'} if category == 'sanctions' else {'provider_intelligence', 'onchain', 'document', 'fund_provenance', 'history_analysis', 'protocol_event'}
        if rows and any(e.get('semantic') is not None and not relevant(e, subject, network) for e in rows) and not finding.get('claim'):
            add('FINDING_SUBJECT', f'findings[{i}].evidence_ids', 'A finding for another subject requires an explicit scoped claim.')
        if rows and not any(e.get('kind') in allowed for e in rows):
            add('FINDING_COMPATIBILITY', f'findings[{i}].evidence_ids', 'Evidence type does not support this finding category.', finding.get('evidence_ids', []))
        claim = finding.get('claim')
        if claim:
            if claim.get('type') == 'sanctions_identifier_match' and status not in positive:
                add('FINDING_RESULT', f'findings[{i}].claim', 'An identifier-match claim requires a positive structured sanctions result.')
            if not any(relevant(e, claim.get('object'), claim.get('network')) for e in rows):
                add('FINDING_SUBJECT', f'findings[{i}].claim', 'Finding evidence does not cover its declared subject.')
        if (finding.get('assessment') and finding.get('epistemic') == 'fact'
                and finding.get('corroborated') is True and finding.get('severity') in ('HIGH', 'CRITICAL')):
            if not claim or not rows or all((e.get('semantic') or {}).get('verification') in (
                    'provider_claim', 'unverified_user_document') for e in rows):
                add('FINDING_CORROBORATION', f'findings[{i}]', 'A serious reviewed finding needs a scoped claim and stronger evidence than an unverified label or document.')
            if finding.get('fund_continuity') == 'confirmed' and not (finding.get('transaction_ids') and
                    any(e.get('kind') in ('onchain', 'fund_provenance', 'protocol_event') for e in rows)):
                add('FINDING_CONTINUITY', f'findings[{i}]', 'Confirmed continuity needs referenced transfer events and tracing evidence.')
            if finding.get('subject_identifier_match') is True and finding.get('network_applicability_reviewed') is True:
                from sanctions_identity import exact_subject_records
                if not any(eid in finding.get('evidence_ids', []) for _, eid in exact_subject_records(report)):
                    add('FINDING_SANCTIONS_SCOPE', f'findings[{i}]', 'A subject identifier finding needs a matching official record for the subject network.')
    for name in ('address_assessment', 'transaction_assessment'):
        assessment = report.get(name, {})
        if assessment.get('risk') in ('MEDIUM', 'HIGH', 'CRITICAL'):
            rows = [evidence[e] for e in assessment.get('evidence_ids', []) if e in evidence]
            if not any(relevant(e, subject, network) for e in rows):
                add('ASSESSMENT_EVIDENCE_SUBJECT', name + '.evidence_ids', 'Risk conclusion requires evidence for the assessed object and network.')
    claims = report.get('summary_claims')
    if claims is not None:
        expected = summary_claims(report)
        if claims != expected:
            add('SUMMARY_CLAIMS', 'summary_claims', 'Summary claims must preserve material findings, sanctions, source status and execution coverage.')
    return issues


def summary_claims(report):
    """Keep confirmed findings visible independently of the overall UNKNOWN assessment."""
    return {'finding_ids': [f['id'] for f in report.get('findings', []) if f.get('epistemic') == 'fact' and f.get('severity') in ('HIGH', 'CRITICAL')],
            'sanctions_status': report.get('sanctions', {}).get('status'),
            'source_of_funds_status': report.get('source_of_funds', {}).get('status'),
            'execution': {k: v.get('status') for k, v in report.get('checks', {}).items()}}
