#!/usr/bin/env python3
"""Render validated observations as a localized, private, offline HTML report."""
import argparse
import base64
import hashlib
import html
import json
import sys
from decimal import Decimal, localcontext
from pathlib import Path
from urllib.parse import urlsplit
from review import validate
from localization import catalog, localized_view, number, date

ROOT = Path(__file__).resolve().parents[1]


class PublicationGateError(ValueError):
    """Structured publication failure with machine-readable diagnostics."""
    def __init__(self, issues):
        self.issues = issues
        super().__init__(json.dumps({'error': 'PUBLICATION_BLOCKED', 'issues': issues}, ensure_ascii=False))


def publication_issues(report):
    """Return structured errors when a record is not ready for production release."""
    issues = []
    def add(code, field, message):
        issues.append({'severity': 'ERROR', 'code': code, 'field': field, 'evidence_ids': [], 'message': message})
    investigation = report.get('investigation') if isinstance(report, dict) else None
    if not isinstance(investigation, dict) or investigation.get('origin') not in ('LIVE', 'RECORDED_HTTP'):
        add('PUBLICATION_PROVENANCE_REQUIRED', 'investigation', 'Production reports require declared live acquisition provenance.')
    elif investigation.get('validation_version') != '1.8':
        add('PUBLICATION_PROFILE_REQUIRED', 'investigation.validation_version', 'Production reports require the strict v1.8 investigation profile.')
    if not isinstance(investigation, dict) or not investigation.get('created_at') or investigation.get('object_type') not in ('address', 'transaction'):
        add('PUBLICATION_INVESTIGATION_INCOMPLETE', 'investigation', 'Production reports require investigation creation time and object type.')
    for collection in ('sources', 'evidence'):
        rows = report.get(collection, []) if isinstance(report, dict) else []
        for index, row in enumerate(rows if isinstance(rows, list) else []):
            if not isinstance(row, dict) or not row.get('origin') or not row.get('scope'):
                add('PUBLICATION_LINEAGE_INCOMPLETE', f'{collection}[{index}]', 'Production observations require explicit acquisition origin and scope.')
    from investigation_record import TYPES
    checks = report.get('checks') if isinstance(report, dict) else None
    if not isinstance(checks, dict) or set(checks) != set(TYPES):
        add('PUBLICATION_CHECKS_REQUIRED', 'checks', 'Production reports require explicit records for all six check types.')
    else:
        for kind in TYPES:
            check = checks[kind]
            if not isinstance(check, dict):
                add('PUBLICATION_CHECK_REQUIRED', f'checks.{kind}', 'Production reports require an explicit check record.')
            elif check.get('status') != 'NOT_PERFORMED' and not check.get('performed_at'):
                add('PUBLICATION_CHECK_TIME_REQUIRED', f'checks.{kind}.performed_at', 'Production checks require a recorded execution time.')
    for index, item in enumerate(report.get('evidence', [])):
        sem = item.get('semantic', {})
        if not sem.get('subjects') or not sem.get('verification') or not isinstance(sem.get('limitations'), list) or not sem.get('limitations'):
            add('PUBLICATION_EVIDENCE_CONTEXT', f'evidence[{index}].semantic', 'Evidence requires subjects, networks, verification status and limitations.')
    if isinstance(report, dict) and report.get('demo'):
        add('PUBLICATION_DEMO', 'demo', 'Demonstration records cannot be published as production reports.')
    return issues


def esc(value):
    return html.escape(str(value), quote=True)


def safe_link(url, label):
    try:
        parsed = urlsplit(str(url))
        safe = parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password
    except ValueError:
        safe = False
    return f'<a href="{esc(url)}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">{esc(label)}</a>' if safe else esc(label)


def amount(item, language=None, ui=None):
    if item['decimals'] is None:
        return f"{item['amount_raw']} {item['asset']} ({ui['raw'] if ui else 'raw units; precision unknown'})"
    with localcontext() as context:
        context.prec = max(80, len(item['amount_raw']) + item['decimals'] + 1)
        value = Decimal(item['amount_raw']).scaleb(-item['decimals'])
        text = number(value, language) if language else format(value, 'f')
    return f"{text} {item.get('symbol', item['asset'])}"


def native_execution_label(check):
    status = check.get('status')
    if status == 'matched' and check.get('confirmed') is True:
        return 'execution_confirmed'
    if status in ('pending', 'unconfirmed') or (status == 'matched' and check.get('confirmed') is False):
        return 'execution_unconfirmed'
    return 'execution_unknown'


def summary_routes(report, flows, cross_edges):
    """Select subject routes and a bounded set of confirmed transfer edges."""
    from protocol_evidence import txkey
    subject = report.get('subject_node_id', report.get('subject'))
    subject_tx = txkey(report.get('subject'))
    verified = {row.get('protocol_action_id') for row in report.get('native_protocol_checks', [])
                if native_execution_label(row) == 'execution_confirmed'}
    groups = {}
    for edge in cross_edges:
        groups.setdefault(edge['protocol_action_id'], []).append(edge)
    for action, edges in groups.items():
        if action in verified and len(edges) <= 8 and any(
                (subject_tx and txkey(e.get('txid')) == subject_tx) or subject in (e['from'], e['to']) for e in edges):
            return edges
    candidates = [f for f in flows if f.get('confirmed') is True and f.get('relation') == 'onchain']
    exact = [f for f in candidates if (subject_tx and txkey(f.get('txid')) == subject_tx) or subject in (f['from'], f['to'])]
    material = [f for f in report['findings'] if f['epistemic'] == 'fact' and f.get('material') and not f.get('resolved')]
    finding_evidence = {eid for f in material for eid in f['evidence_ids']}
    finding_events = {event for f in material for event in f.get('transaction_ids', [])}
    ranked = sorted(exact, key=lambda f: (f.get('transaction_id') in finding_events,
                    bool(finding_evidence.intersection(f['evidence_ids'])), f.get('time', '')), reverse=True)
    if ranked and ranked[0].get('edge_semantics') == 'utxo_input':
        first = ranked[0]
        outputs = [f for f in candidates if f['from'] == first['to'] and f.get('edge_semantics') == 'utxo_output']
        if len(outputs) == 1 and outputs[0] not in ranked[:4]:
            return [first, outputs[0]]
    return ranked[:5]


def render(report, language=None, *, _bundle_dir=None, mode=None):
    from copy import deepcopy
    from identity import canonicalize_report
    # Validate original identities before canonicalization can merge conflicting nodes.
    from review import validation_issues
    original_issues = [i for i in validation_issues(report) if i['severity'] == 'ERROR']
    if original_issues:
        raise PublicationGateError(original_issues)
    report = canonicalize_report(deepcopy(report))
    if _bundle_dir is not None:
        from evidence_package import validate_package, validate_artifact
        if (_bundle_dir / 'report.html').exists():
            validate_package(_bundle_dir)
        from urllib.parse import urlsplit
        for evidence_item in report.get('evidence', []):
            locator = evidence_item.get('locator', '')
            if locator.startswith('evidence/'):
                validate_artifact(_bundle_dir, urlsplit(locator).path, evidence_item.get('artifact_sha256', ''))
    if mode is None:
        mode = 'diagnostic' if report.get('demo') or report.get('investigation', {}).get('origin') == 'TEST_FIXTURE' else 'production'
    if mode not in ('production', 'diagnostic'):
        raise ValueError('mode must be production or diagnostic.')
    from review import validation_issues
    errors = [i for i in validation_issues(report) if i['severity'] == 'ERROR']
    if mode == 'production':
        errors.extend(publication_issues(report))
        from urllib.parse import unquote, urlsplit
        for index, item in enumerate(report.get('evidence', [])):
            parsed = urlsplit(str(item.get('locator', '')))
            if parsed.scheme == 'file':
                path = Path(unquote(parsed.path))
                if (not path.is_file() or path.is_symlink() or
                        hashlib.sha256(path.read_bytes()).hexdigest() != item.get('artifact_sha256')):
                    errors.append({'severity': 'ERROR', 'code': 'EVIDENCE_FILE_INVALID',
                                   'field': f'evidence[{index}].locator', 'evidence_ids': [item.get('id')],
                                   'message': 'Saved evidence is missing, linked, or its digest differs.'})
    if errors:
        raise PublicationGateError(errors)
    language, ui = catalog(report, language)
    report = localized_view(report, language)
    if mode == 'production':
        # The summary uses validated classifications, not unverified free-text claims.
        report['summary'] = ' · '.join([ui.get(report['sanctions']['status'], report['sanctions']['status']),
                                      ui['sof'] + ': ' + ui.get(report['source_of_funds']['status'], report['source_of_funds']['status'])])
    def t(key): return esc(ui[key])
    def refs(ids):
        return ' '.join(f'<a class="ref" href="#e-{esc(i)}">{esc(i)}</a>' for i in ids)
    def items(values):
        return '<ul>' + ''.join('<li>'+esc(v)+'</li>' for v in values)+'</ul>' if values else '<p>'+t('unknown')+'</p>'
    def section(key, body, note=None):
        return f'<section class="panel"><h2>{t(key)}</h2>'+('<p class="muted">'+t(note)+'</p>' if note else '')+body+'</section>'
    nodes = report.get('nodes', [])
    node_index = {n['id']: n for n in nodes}
    flows = []
    for original in report.get('flows', []):
        flow = dict(original)
        if not flow.get('service_boundary'):
            flow['service_boundary'] = next((node_index.get(flow[k], {}).get('kind') for k in ('from','to') if node_index.get(flow[k], {}).get('kind') in ('cex','bridge','service')), None)
        flows.append(flow)
    for item in flows:
        item.setdefault('source_chain', report.get('network'))
        item.setdefault('destination_chain', report.get('network'))
        item.setdefault('counterparty', item.get('to') if item.get('from') == report.get('subject_node_id',report.get('subject')) else item.get('from'))
        item.setdefault('operation','onchain')
        item.setdefault('risk',node_index.get(item.get('counterparty'),{}).get('risk','UNKNOWN'))
    assessment = report['transaction_assessment'] if report['transaction_assessment']['assessed'] else report['address_assessment']
    risk = assessment['risk']
    from semantic import summary_claims
    key_ids = set(summary_claims(report)['finding_ids'])
    key_ids.difference_update(f['id'] for f in report['findings'] if f.get('resolved'))
    key_ids.update(f['id'] for f in report['findings'] if f['epistemic'] == 'fact'
                   and f.get('material') is True and not f.get('resolved'))
    key_findings = ''.join('<p><strong>'+esc(f['statement'])+'</strong>'+refs(f['evidence_ids'])+'</p>'
                           for f in report['findings'] if f['id'] in key_ids)
    findings = ''.join('<article class="finding"><span class="tag">'+t(f['epistemic'])+'</span><h3>'+esc(f['statement'])+'</h3><p>'+esc(f.get('meaning',ui['ownership']))+'</p>'+''.join('<p><strong>'+t(label)+'</strong>: '+esc(f[key])+'</p>' for key,label in (('funds_link','graph'),('reliability','confidence'),('unknowns','limitations')) if f.get(key))+refs(f['evidence_ids'])+'</article>' for f in report['findings']) or '<p>'+t('no_findings')+'</p>'
    breakdown = ''
    for key in ('sanctions','fraud','stolen_funds','mixers','high_risk_services','patterns','unknown_sources'):
        related = [f for f in report['findings'] if f.get('category') == key]
        # Negative results require a documented, evidence-linked check, not silence.
        check = report.get('category_checks', {}).get(key, {})
        negative = check.get('status') == 'not_detected' and check.get('evidence_ids') and all(i in {e['id'] for e in report['evidence']} for i in check['evidence_ids'])
        status = 'detected' if related else 'not_detected' if negative else 'not_checked'
        breakdown += '<article class="source risk-category '+status+'"><strong>'+t(key)+'</strong><p>'+t(status)+'</p>'+''.join('<p>'+esc(f['statement'])+'</p>'+refs(f['evidence_ids']) for f in related)+(refs(check.get('evidence_ids',[])) if negative else '')+'</article>'
    coverage = ''
    for s in report['sources']:
        c = s.get('history', s.get('completeness', {}))
        if not isinstance(c, dict): c = {}
        complete = c.get('reached_end', s.get('reached_end'))
        state = 'complete' if complete is True else 'partial' if complete is False or s['status'] == 'partial' else 'unknown'
        observed = [tx for tx in report.get('transactions', []) if tx.get('source_id') == s['id']]
        period = ('<p>'+t('from')+': '+esc(date(min(tx['time'] for tx in observed),language))+' · '+t('to')+': '+esc(date(max(tx['time'] for tx in observed),language))+'</p>') if observed else ''
        count = esc(number(len(observed),language)) if observed or s.get('status') == 'ok' and complete is True else t('unknown')
        coverage += '<article class="source"><strong>'+esc(s['id'])+'</strong><p class="coverage-state">'+t(state)+'</p><p>'+t('transfers')+': '+count+'</p>'+period+'<p>'+esc(s.get('coverage', ui['unknown']))+'</p>'+('<p>'+esc(c.get('reason', ''))+'</p>' if c else '')+'</article>'
    coverage += '<article class="source"><strong>'+t('sof')+'</strong><p>'+t(report['source_of_funds']['status'])+'</p></article>'
    def evidence_refs(ids):
        known = {e.get('id') for e in report.get('evidence', [])}
        return ''.join(refs([eid]) for eid in ids if eid in known)
    sof = report.get('source_of_funds', {})
    sof_research = report.get('receipt_source_research') or {}
    selected_ids = set(sof.get('selected_transfer_ids', []))
    receipt_id = sof_research.get('receipt_event_id')
    if receipt_id:
        selected_ids = {receipt_id}
    receipt_rows = [tx for tx in report.get('transactions', []) if tx.get('id') in selected_ids]
    if not receipt_rows:
        receipt_rows = [tx for tx in (report.get('receipt_research') or {}).get('transfers', [])
                        if tx.get('id') in selected_ids]
    receipt_cards = []
    for tx in receipt_rows:
        detail = '<p>'+t('receipt_txid')+': '+esc(tx.get('txid', ui['unknown']))+'</p>'
        if tx.get('event_locator'):
            locator = str(tx['event_locator'])
            detail += '<p>'+t('receipt_vout' if locator.startswith('vout/') else 'type')+': '+esc(locator.removeprefix('vout/'))+'</p>'
        if tx.get('amount_raw') is not None and tx.get('decimals') is not None:
            detail += '<p>'+t('receipt_amounts')+': '+esc(amount(tx, language, ui))+'</p>'
        if tx.get('from'): detail += '<p>'+t('from')+': '+esc(tx['from'])+'</p>'
        if tx.get('to'): detail += '<p>'+t('to')+': '+esc(tx['to'])+'</p>'
        receipt_cards.append('<article class="source"><strong>'+t('receipt_transfer')+'</strong>'+detail+evidence_refs(tx.get('evidence_ids', []))+'</article>')
    sof_research_html = '<div class="source-grid">'+''.join(receipt_cards)+'</div>' if receipt_cards else '<p>'+t('unknown')+'</p>'
    if sof_research:
        research_status = sof_research.get('status')
        status_key = 'research_status_' + str(research_status).lower() if research_status else None
        sof_research_html += '<p>'+t('receipt_selection')+': '+(t(status_key) if status_key in ui else t('unknown'))+'</p>'
        sof_research_html += '<p>'+t('evidence')+': '+evidence_refs(sof_research.get('evidence_ids', []))+'</p>'
        for key, label in (('reviewed_items', 'reviewed_branches'), ('unresolved_branches', 'unresolved_boundaries'), ('candidate_prior_inflows', 'candidate_prior_inflows'), ('required_documents', 'required_documents'), ('stopping_conditions', 'stopping_conditions')):
            values = sof_research.get(key, [])
            if values:
                rendered = []
                for value in values:
                    if isinstance(value, dict):
                        parts = [esc(value.get(field, '')) for field in ('txid', 'reason') if value.get(field)]
                        rendered.append(' · '.join(parts))
                    else:
                        rendered.append(esc(value))
                sof_research_html += '<h3>'+t(label)+'</h3><ul>'+''.join('<li>'+value+'</li>' for value in rendered)+'</ul>'
        if sof_research.get('candidate_prior_inflows'):
            sof_research_html += '<p>'+t('candidate_inflows_not_continuity')+'</p>'
        sof_research_html += items(sof_research.get('limitations', []))
    if report.get('sof_documents'):
        sof_research_html += items(report['sof_documents'])
        for comparison in report.get('document_comparisons', []):
            sof_research_html += evidence_refs(comparison['evidence_ids'])
    native_checks_html = ''
    native_checks = report.get('native_protocol_checks', [])
    if native_checks:
        cards = []
        for check in native_checks:
            status = check.get('status')
            native_id = check.get('native_txid')
            reference = '<p>'+t('protocol_reference')+': '+esc(check.get('protocol_txid') or ui['unknown'])+'</p>'
            status_key = 'native_status_' + str(status).lower() if status else None
            execution = '<p>'+t('native_status')+': '+(t(status_key) if status_key in ui else t('unknown'))+'</p>'
            execution += '<p>'+t('native_confirmation_status')+': '+t(native_execution_label(check))+'</p>'
            if native_id: execution += '<p>'+t('txid')+': '+esc(native_id)+'</p>'
            if check.get('vout') is not None: execution += '<p>'+t('receipt_vout')+': '+esc(str(check['vout']))+'</p>'
            if isinstance(check.get('outspend'), dict) and type(check['outspend'].get('spent')) is bool:
                execution += '<p>'+t('spend_status')+': '+t('outpoint_spent' if check['outspend']['spent'] else 'outpoint_unspent')+'</p>'
            if check.get('spending_txid'): execution += '<p>'+t('spending_txid')+': '+esc(check['spending_txid'])+'</p>'
            limitations = check.get('limitations', [])
            cards.append('<article class="source"><strong>'+t('protocol_action')+' · '+esc(check.get('protocol_action_id', ui['unknown']))+'</strong>'+reference+execution+('<h3>'+t('limitations')+'</h3>'+items(limitations) if limitations else '')+evidence_refs(check.get('evidence_ids', []))+'</article>')
        native_checks_html = '<section class="panel"><h2>'+t('protocol_checks')+'</h2><div class="source-grid">'+''.join(cards)+'</div></section>'
    def source_display_url(url):
        from urllib.parse import urlsplit
        return safe_link(url, url) if url and urlsplit(str(url)).scheme in ('http', 'https') else esc(ui['local'])
    sources = ''.join('<article class="source"><strong>'+esc(s['id'])+'</strong> · <span class="tag">'+esc(ui.get(s['status'],ui['unknown']))+'</span><p>'+source_display_url(s.get('url'))+'</p><small>'+t('retrieved')+': '+esc(date(s['retrieved_at'],language) if s.get('retrieved_at') else ui['unknown'])+'</small><p>'+esc(s.get('coverage',ui['unknown']))+'</p></article>' for s in report['sources'])
    def evidence_artifact_link(item):
        locator = str(item.get('locator', ''))
        digest = item.get('artifact_sha256', item.get('id', ''))
        label = ui['local']+' · '+str(digest)[:16]
        if _bundle_dir is not None and locator.startswith('evidence/'):
            return f'<a href="{esc(locator)}" download>{esc(label)}</a>'
        return safe_link(locator, locator if locator.startswith('https:') else label)
    evidence = ''.join('<article id="e-'+esc(e['id'])+'" class="source"><strong>'+esc(e['id'])+' · '+esc(e['source_id'])+'</strong><p>'+esc(e['observation'])+'</p><small>'+evidence_artifact_link(e)+'</small></article>' for e in report['evidence'])
    scope_labels = {'address_sanctions':'sanctions','address_risk':'risks','transaction':'transaction','transaction_history':'timeline','source_of_funds':'sof','cross_chain':'source_chain'}
    scope_coverage = ''
    for kind, check in report.get('checks', {}).items():
        label = ui.get(scope_labels.get(kind, kind), ui['unknown'])
        status_key = {'COMPLETED':'completed','PARTIAL':'partial','FAILED':'error','NOT_PERFORMED':'not_checked'}.get(check.get('status'), 'unknown')
        scope_coverage += '<article class="source"><strong>'+esc(label)+'</strong><p class="coverage-state">'+t(status_key)+'</p></article>'
    scope_block = '<section class="panel"><h2>'+t('coverage')+'</h2><div class="source-grid">'+scope_coverage+'</div></section>' if scope_coverage else ''
    event_index = {event['transaction_id']: event for event in report.get('timeline_events', [])}
    event_rows = []
    for tx in sorted(report.get('transactions', []), key=lambda tx: tx['time']):
        event = event_index.get(tx['id'])
        if event:
            reasons = ' '.join('<span class="tag">'+t(reason)+'</span>' for reason in event['reasons'])
            event_rows.append('<li data-key-event="'+esc(tx['id'])+'" data-asset="'+esc(tx['asset'])+'" data-time="'+esc(tx['time'])+'" data-reasons="'+esc(' '.join(event['reasons']))+'"><time>'+esc(date(tx['time'],language))+'</time><div>'+reasons+'<p><button class="event-link" data-tx="'+esc(tx['id'])+'">'+esc(amount(tx,language,ui))+'</button></p>'+refs(event['evidence_ids'])+'</div></li>')
    event_body = '<div class="filters"><label>'+t('type')+'<select id="event-filter"><option value="">'+t('event_all')+'</option>'+''.join('<option value="'+key+'">'+t(key)+'</option>' for key in ('largest_inflow','largest_outflow','service_interaction','finding_link'))+'</select></label></div><ol id="key-events" class="timeline">'+''.join(event_rows)+'</ol><p id="events-empty">'+t('events_empty')+'</p>'
    timeline = ''.join('<li data-event="'+esc(tx['id'])+'" data-asset="'+esc(tx['asset'])+'" data-time="'+esc(tx['time'])+'"><time>'+esc(date(tx['time'],language))+'</time><div><button class="event-link" data-tx="'+esc(tx['id'])+'">'+esc(amount(tx,language,ui))+'</button><p>'+esc(node_index.get(tx['from'],{}).get('label',tx['from']))+' → '+esc(node_index.get(tx['to'],{}).get('label',tx['to']))+'</p>'+safe_link(tx.get('explorer_url'),tx['txid'])+refs(tx['evidence_ids'])+'</div></li>' for tx in sorted(report.get('transactions',[]),key=lambda tx:tx['time']))
    movement = ''.join('<article class="source"><strong>'+esc(amount(f,language,ui))+'</strong><p>'+esc(node_index.get(f['from'],{}).get('label',f['from']))+' → '+esc(node_index.get(f['to'],{}).get('label',f['to']))+'</p><p>'+t('boundary' if f.get('service_boundary') else 'ownership')+'</p>'+refs(f['evidence_ids'])+'</article>' for f in flows[:6]) or '<p>'+t('empty')+'</p>'
    sanctions_key = 'sanctions_UNKNOWN' if report['sanctions']['status']=='UNKNOWN' else report['sanctions']['status']
    from protocol_evidence import display_projection
    cross_nodes, cross_edges = display_projection(report, transaction_nodes=True)
    routes = summary_routes(report, flows, cross_edges)
    route_evidence = list(dict.fromkeys(e for route in routes for e in route['evidence_ids']))
    amounts = list(dict.fromkeys(amount(f, language, ui) for f in routes
                                if f.get('amount_raw') is not None and not f.get('amount_unknown')))
    primary_limits = list(dict.fromkeys([*sof.get('limitations', []), *report['limitations'][:1]]))
    summary_details = (section('sof', '<p>'+esc(sof.get('explanation', ui['unknown']))+'</p>'+refs(sof['evidence_ids']))
                       +section('graph', '<img id="summary-graph" hidden alt="'+t('graph')+'"><p>'+t('route_selection')+'</p>'
                                +('<p>'+esc(' · '.join(amounts))+'</p>' if amounts else '')
                                +(evidence_refs(route_evidence) if routes else '<p>'+t('empty')+'</p>'), 'ownership')
                       +section('limitations', items(primary_limits))
                       +section('recommendations', items(report['recommendations']))
                       +'<p>'+t('summary_evidence_note')+'</p><p class="muted">'+t('footer')+'</p>')
    body = f'''<header><a class="brand" href="#">◈ {t('brand')}</a><nav><button id="theme">{t('theme')}</button><select id="print-mode" aria-label="{t('print')}"><option value="summary">{t('summary_mode')}</option><option value="full">{t('full_mode')}</option></select><button id="print">{t('print')}</button></nav></header><main>
    {'<div class="demo">'+t('demo')+'</div>' if report.get('demo') else ''}
    <div class="eyebrow">{esc(report['case_id'])} · {esc(date(report['reported_at'],language))}</div><h1>{t('title')}</h1><p class="object">{esc(report.get('subject',report['scope']))}</p><p class="muted">{esc(report.get('network',''))} · {t('sof' if report.get('receipt_source_research') else 'risks')}</p><p class="muted">{esc(report['scope'])}</p>
    <section class="verdict {esc(risk.lower())}"><span class="tag">{t('transaction') if report['transaction_assessment']['assessed'] else t('address')}</span>{'<h2 class="high-sanctions">'+t('HIGH')+' · '+t('identifier_match')+'</h2><p>'+t(risk)+'</p>' if report['sanctions'].get('status') == 'identifier_match' and not report['transaction_assessment']['assessed'] else '<h2>'+t(risk)+'</h2>'}<p>{esc(report['summary'])}</p><p>{esc(assessment['rationale'])}</p>{refs(assessment['evidence_ids'])}{key_findings}</section>
    <div class="metrics"><article><small>{t('confidence')}</small><h3>{t('conf_'+assessment['confidence'])}</h3><p>{t('confidence_note')}</p></article><article><small>{t('transfers')}</small><h3>{esc(number(len(report.get('transactions',[])),language)) if report.get('transactions') or report.get('checks', {}).get('transaction_history', {}).get('status') in ('COMPLETED', 'PARTIAL') or report.get('checks', {}).get('transaction', {}).get('status') in ('COMPLETED', 'PARTIAL') else t('unknown')}</h3><p>{t('scope_note')}</p></article><article><small>{t('sof')}</small><h3>{t(report['source_of_funds']['status'])}</h3><p>{t('ownership')}</p></article></div>
    {scope_block}
    <div class="summary-only">{summary_details}</div>
    <div class="full-only">
    {section('findings',findings)}
    {section('sof','<p>'+esc(sof.get('explanation',ui['unknown']))+'</p>'+refs(sof.get('evidence_ids', []))+sof_research_html)}
    {native_checks_html}
    {section('coverage','<div class="source-grid">'+coverage+'</div><p>'+t(sanctions_key)+'</p>'+refs(report['sanctions']['evidence_ids']),'coverage_note')}
    </div>
    <section class="panel analytics"><h2>{t('activity')}</h2><div class="filters"><label>{t('asset')}<select id="analytics-asset"><option value="">{t("all_assets")}</option></select></label><label>{t('from')}<input type="date" id="analytics-since"></label><label>{t('to')}<input type="date" id="analytics-until"></label></div><div id="activity-chart" class="chart" role="img" aria-label="{t('activity')}"></div><img id="activity-print" class="print-chart" hidden alt="{t('activity')}"><h2 id="volume-title">{t('volume')}</h2><div id="volume-chart" class="chart" role="img" aria-label="{t('volume')}"></div><img id="volume-print" class="print-chart" hidden alt="{t('volume')}"><p id="analytics-empty" aria-live="polite"></p><p class="muted">{t('analytics_note')}</p></section>
    <div class="full-only">
    {section('graph','<div class="source-grid">'+movement+'</div>','scope_note')}
    {section('key_events',event_body,'event_note')}
    {section('risks','<div class="source-grid">'+breakdown+'</div>','coverage_note')}
    <div class="columns">{section('limitations',items(report['limitations'])+'<p>'+esc(report['stop_reason'])+'</p>')}{section('recommendations',items(report['recommendations']))}</div>
    <details id="investigation-details" class="investigation"><summary>{t('details')}</summary>
    <section class="panel"><div class="section-head"><div><h2>{t('graph')}</h2><p>{t('ownership')}</p></div><button id="fit">{t('fit')}</button><button id="more">{t('more')}</button><label class="group-control"><input id="group-nodes" type="checkbox" checked> {t('group_toggle')}</label></div>
    <div class="filters"><label>{t('asset')}<select id="asset"><option value="">{t('all_assets')}</option></select></label><label>{t('relation')}<select id="relation"><option value="">{t('all_types')}</option><option value="onchain">{t('onchain')}</option><option value="protocol">{t('protocol_link')}</option><option value="indirect">{t('indirect')}</option><option value="hypothesis">{t('hypothesized')}</option><option value="unknown">{t('continuation')}</option></select></label><label>{t('from')}<input type="date" id="since"></label><label>{t('to')}<input type="date" id="until"></label><label>{t('type')}<select id="blockchain"><option value="">{t('all_types')}</option></select></label><label>{t('service')}<select id="counterparty"><option value="">{t('all_types')}</option></select></label><label>{t('type')}<select id="operation"><option value="">{t('all_types')}</option></select></label><label>{t('risks')}<select id="risk-filter"><option value="">{t('all_types')}</option></select></label></div>
    <div id="graph" role="img" aria-label="{t('graph')}"></div><img id="graph-print" alt="{t('graph')}"><div id="details" aria-live="polite">{t('graph_help')}</div><p class="legend">━━ {t('onchain')} · ┄┄ {t('indirect')} · ··· {t('hypothesized')} · ◆ {t('boundary')}</p><p id="graph-count" class="muted"></p></section>
    {section('timeline','<ol class="timeline">'+(timeline or '<li>'+t('empty')+'</li>')+'</ol>','timeline_note')}
    {section('sof','<p>'+esc(report['source_of_funds'].get('explanation',ui['unknown']))+'</p>'+refs(report['source_of_funds']['evidence_ids']))}
    {section('sources','<div class="source-grid">'+sources+'</div><details><summary>'+t('evidence')+'</summary>'+evidence+'</details>')}
    {section('methodology','<p>'+t('methodology_note')+'</p><p>'+esc(report['scope'])+'</p>')}
    </details></div><footer class="full-only">{t('footer')}</footer></main>'''
    payload = {'language':language,'ui':ui,'subject':report.get('subject_node_id',report.get('subject')),
               'summary_route_ids': [f['id'] for f in routes],
               'nodes':[{k:n[k] for k in ('id','label','kind','risk','evidence_ids') if k in n} for n in nodes]+[{**{k:n[k] for k in ('id','label','kind','risk','evidence_ids') if k in n},'action':n.get('action')} for n in cross_nodes if n['id'] not in node_index],
               'transactions':[{**{k:tx[k] for k in ('id','txid','from','to','time','asset','amount_raw','decimals','evidence_ids','blockchain','counterparty','operation','risk','confirmed') if k in tx},'amount':amount(tx,language,ui),'blockchain':tx.get('blockchain',tx.get('chain', report.get('network'))),
                   'operation':tx.get('operation','onchain'),'counterparty':tx.get('to') if tx.get('from')==report.get('subject_node_id',report.get('subject')) else tx.get('from'),
                   'risk':node_index.get(tx.get('to'),{}).get('risk','UNKNOWN')} for tx in report.get('transactions',[])],
               'flows':[{**{k:f[k] for k in ('id','from','to','asset','time','relation','service_boundary','evidence_ids','explorer_url','edge_semantics','destination_tag','amount_basis','transaction_id','source_chain','destination_chain','counterparty','operation','risk') if k in f},'amount':amount(f,language,ui)} for f in flows]+[{
                   **{k:f[k] for k in ('id','from','to','asset','time','relation','evidence_ids','edge_semantics','native_confirmation','native_confirmation_status','status','operation','source_chain','destination_chain','counterparty','risk','fees','refunds','streaming','source_evidence_ids','conflicts') if k in f},
                   'amount':amount(f,language,ui) if f.get('decimals') is not None and f.get('amount_raw') and not f.get('amount_unknown') else str(f.get('amount', ui['unknown'])),'cross_chain':f.get('cross_chain', True),
                   'txid':f.get('txid'),'confidence':f.get('confidence'),'limitations':f.get('limitations',[]),
                   'action':f.get('action'),'kind':f.get('kind')} for f in cross_edges]}
    data = json.dumps(payload,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    css = (ROOT/'assets/report.css').read_text()
    scripts = [(ROOT/p).read_text() for p in ('assets/vendor/cytoscape.min.js','assets/vendor/echarts.min.js','assets/graph-model.js','assets/report.js')]
    hashes = ' '.join("'sha256-"+base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()+"'" for s in scripts)
    csp = f"default-src 'none'; script-src {hashes}; style-src 'unsafe-inline'; img-src data:; connect-src 'none'; font-src 'none'; base-uri 'none'; form-action 'none'"
    return f'<!doctype html><html lang="{esc(language)}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="{esc(csp)}"><title>{t("title")} · {esc(report["case_id"])}</title><style>{css}</style></head><body>{body}<script id="dataset" type="application/json">{data}</script>'+''.join('<script>'+s+'</script>' for s in scripts)+'</body></html>'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--language',help='Explicit BCP 47 language tag; otherwise use investigation.language.')
    parser.add_argument('--mode',choices=('production','diagnostic'),default='production',help='Production publication is the default. Use diagnostic only for demos or internal review.')
    args = parser.parse_args()
    try:
        document = render(json.loads(args.input.read_text(encoding='utf-8')), args.language, mode=args.mode)
        with args.output.open('x',encoding='utf-8') as output: output.write(document)
        print(str(args.output.resolve()))
        return 0
    except (OSError,ValueError,KeyError,TypeError) as error:
        print(str(error),file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
