"""Structured evidence and scope diagnostics. Errors block publication."""
import re
from urllib.parse import urlsplit
from review import valid_time
from investigation_record import TYPES, STATUSES, ORIGINS


def diagnostics(report):
    issues = []
    def add(code, field, message, evidence=(), severity='ERROR'):
        issues.append({'severity': severity, 'code': code, 'field': field,
                       'evidence_ids': list(evidence), 'message': message})
    metadata = report.get('investigation')
    if metadata is None:
        if report.get('demo') is False or any(s.get('origin') in ('LIVE', 'RECORDED_HTTP') for s in report.get('sources', [])):
            add('ORIGIN_REQUIRED', 'investigation', 'A live report requires structured origin metadata.')
        return issues
    origin = metadata.get('origin')
    if origin not in ORIGINS:
        add('ORIGIN_INVALID', 'investigation.origin', 'Unknown investigation origin.')
    if report.get('demo') != (origin == 'SYNTHETIC_DEMO'):
        add('ORIGIN_CONFLICT', 'demo', 'Demo marking conflicts with investigation origin.')
    if not valid_time(metadata.get('created_at')):
        add('TIME_INVALID', 'investigation.created_at', 'Creation time must include a timezone.')
    sources = {s.get('id'): s for s in report.get('sources', [])}
    evidence = {e.get('id'): e for e in report.get('evidence', [])}
    live = origin in ('LIVE', 'RECORDED_HTTP')
    allowed = {'LIVE', 'RECORDED_HTTP', 'USER_DOCUMENT'} if live else {origin}
    for kind, rows in (('sources', report.get('sources', [])), ('evidence', report.get('evidence', []))):
        for i, row in enumerate(rows):
            field = f'{kind}[{i}]'
            if row.get('origin') not in allowed:
                add('ORIGIN_MIXED', field + '.origin', 'Observation origin conflicts with investigation origin.', [row.get('id')] if kind == 'evidence' else [])
            if not row.get('scope'):
                add('SCOPE_MISSING', field + '.scope', 'Observation scope is required.')
            stamp = row.get('retrieved_at' if kind == 'sources' else 'observed_at')
            if not valid_time(stamp):
                add('TIME_INVALID', field, 'Observation time must include a timezone.')
            if kind == 'evidence':
                source = sources.get(row.get('source_id'))
                if not source:
                    add('SOURCE_MISSING', field + '.source_id', 'Evidence source does not exist.', [row.get('id')])
                elif source.get('origin') != row.get('origin'):
                    add('LINEAGE_CONFLICT', field, 'Evidence origin differs from its acquisition source.', [row.get('id')])
            if live:
                for key in ('url', 'locator'):
                    scheme = urlsplit(str(row.get(key, ''))).scheme.lower()
                    if scheme in ('fixture', 'demo', 'synthetic'):
                        add('FIXTURE_LOCATOR', field + '.' + key, 'Synthetic locator is not allowed in a real investigation.')
            if row.get('origin') == 'USER_DOCUMENT':
                is_document = (row.get('kind') == 'document' and
                               (row.get('semantic') or {}).get('verification') == 'unverified_user_document')
                if kind == 'sources':
                    is_document = row.get('url') == 'user-document:' + str(row.get('id'))
                if not is_document or not re.fullmatch(r'[0-9a-f]{64}', str(row.get('artifact_sha256' if kind == 'evidence' else 'sha256', ''))):
                    add('DOCUMENT_PROVENANCE', field, 'User documents require a saved digest and unverified provenance.')
            if origin == 'RECORDED_HTTP' and row.get('origin') == 'LIVE':
                add('REPLAY_NOT_LIVE', field, 'A replay investigation cannot contain live requests.')
            if (row.get('origin') == 'RECORDED_HTTP' and kind == 'sources' and not
                    (row.get('status') == 'unavailable' and row.get('replay_status') == 'not_in_manifest'
                     and not row.get('artifact') and not row.get('sha256'))):
                if not re.fullmatch(r'[0-9a-f]{64}', str(row.get('sha256', ''))) or not row.get('url', '').startswith('https://') or not row.get('recorded_from'):
                    add('REPLAY_PROVENANCE', field, 'Recorded HTTP requires original HTTPS source, hash and acquisition reference.')
    if live:
        for field in ('summary', 'scope', 'limitations', 'stop_reason'):
            text = str(report.get(field, '')).lower()
            if any(term in text for term in ('entirely synthetic', 'demo dataset', 'demonstration only', 'demo data')):
                add('DEMO_NARRATIVE', field, 'Synthetic narrative conflicts with real investigation metadata.')
    sanctions = report.get('sanctions', {})
    if sanctions.get('status') == 'no_match_in_checked_dataset':
        source = sources.get('OFAC', {})
        if source.get('status') != 'ok' or not sanctions.get('evidence_ids'):
            add('FAILED_LOOKUP_NEGATIVE', 'sanctions.status', 'An unsuccessful lookup cannot establish absence of matches.')
    for i, finding in enumerate(report.get('findings', [])):
        ids = finding.get('evidence_ids', [])
        if not ids or any(e not in evidence for e in ids):
            add('FINDING_EVIDENCE', f'findings[{i}].evidence_ids', 'Each finding requires existing evidence.', ids)
        linked = {evidence[e].get('source_id') for e in ids if e in evidence}
        if any(s not in linked for s in finding.get('source_ids', [])):
            add('FINDING_SOURCE', f'findings[{i}].source_ids', 'Finding sources disagree with evidence lineage.', ids)
    checks = report.get('checks', {})
    if set(checks) != set(TYPES):
        add('CHECKS_REQUIRED', 'checks', 'All six check types must have explicit status.')
    for kind, check in checks.items():
        field = 'checks.' + kind
        status = check.get('status')
        ids = check.get('evidence_ids', [])
        source_ids = check.get('source_ids', [])
        if status not in STATUSES:
            add('CHECK_STATUS', field, 'Unknown check status.')
        if any(s not in sources for s in source_ids) or any(e not in evidence for e in ids):
            add('CHECK_REFERENCE', field, 'Check references an unknown source or evidence.', ids)
        if status != 'NOT_PERFORMED' and not valid_time(check.get('performed_at')):
            add('CHECK_TIME', field, 'Executed check requires a timestamp.')
        if status in ('COMPLETED', 'PARTIAL') and (not ids or not source_ids):
            add('CHECK_EVIDENCE', field, 'Executed check requires sources and evidence.', ids)
        if status == 'NOT_PERFORMED' and (ids or source_ids or check.get('performed_at')):
            add('CHECK_NOT_PERFORMED', field, 'An unperformed check cannot contain execution evidence.')
        if status == 'COMPLETED' and any(sources.get(s, {}).get('status') not in ('ok',) for s in source_ids):
            add('CHECK_FAILED_SOURCE', field, 'Failed or incomplete acquisition cannot support a completed check.', ids)
        if kind == 'transaction' and status in ('COMPLETED', 'PARTIAL'):
            target = check.get('object')
            def same_hash(left, right):
                return (isinstance(left, str) and isinstance(right, str)
                        and re.fullmatch(r'(?:0[xX])?[0-9a-fA-F]{64}', right) is not None
                        and left.lower() == right.lower())
            txs = [t for t in report.get('transactions', []) if t.get('id') == target
                   or t.get('txid') == target or same_hash(t.get('txid'), target)]
            if not txs or not any(set(t.get('evidence_ids', [])) & set(ids) for t in txs):
                add('TRANSACTION_NOT_CHECKED', field, 'Transaction screening requires the selected transaction and its evidence.', ids)
        if kind == 'transaction_history' and status == 'COMPLETED' and check.get('coverage', {}).get('reached_end') is not True:
            add('HISTORY_INCOMPLETE', field, 'Complete history requires verified end-of-range coverage.', ids)
        if status in ('PARTIAL', 'FAILED'):
            visible = report.get('limitations', [])
            if not visible and not check.get('limitations'):
                add('PRESENTATION_LIMITATION', field, 'Material coverage limitations must be visible in the report.')
            if not check.get('limitations'):
                add('CHECK_LIMITATION', field, 'Partial or failed checks require a visible limitation.')
            add('LIMITED_CHECK', field, 'This check has limited or failed coverage.', ids, 'WARNING')
    if metadata.get('object_type') == 'address' and report.get('transaction_assessment', {}).get('assessed') and not report.get('transactions'):
        add('ASSESSMENT_SCOPE', 'transaction_assessment', 'An address lookup is not a transaction assessment.')
    for name in ('address_assessment', 'transaction_assessment'):
        if report.get(name, {}).get('risk') == 'LOW' and any(checks.get(k, {}).get('status') != 'COMPLETED' for k in ('address_sanctions', 'transaction_history', 'source_of_funds')):
            add('LOW_WITH_GAPS', name, 'LOW requires sufficient sanctions, history and economic source coverage.')
    from semantic import diagnostics as semantic_diagnostics
    return issues + semantic_diagnostics(report)
