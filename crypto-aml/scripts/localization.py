"""Locale resolution and validated, agent-authored report presentation catalogs."""
import copy
import json
import re
from datetime import datetime
from pathlib import Path

from babel import Locale
from babel.core import UnknownLocaleError
from babel.dates import format_datetime
from babel.numbers import format_decimal

CATALOGS = Path(__file__).resolve().parents[1] / 'assets/locales'


def resolve_language(explicit=None, request=None, parameter=None):
    """Resolve explicit choice, request inference, then report metadata; never default."""
    value = explicit or request or parameter
    if not value:
        raise ValueError('Specify the report language (--language or report metadata).')
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z]{2,8}(?:-[A-Za-z0-9]{1,8})*', value):
        raise ValueError('Use a BCP 47 language tag.')
    return value


def _narrative_fields(report):
    """Yield stable display paths and original human-readable strings."""
    for key in ('summary', 'scope', 'stop_reason'):
        if isinstance(report.get(key), str) and report[key]:
            yield key, report[key]
    for section, key in (('address_assessment', 'rationale'), ('transaction_assessment', 'rationale'), ('source_of_funds', 'explanation')):
        value = report.get(section, {}).get(key)
        if isinstance(value, str) and value:
            yield f'{section}.{key}', value
    for key in ('limitations', 'recommendations', 'sof_documents'):
        for index, value in enumerate(report.get(key, [])):
            if isinstance(value, str) and value:
                yield f'{key}[{index}]', value
    for section in ('findings', 'sources', 'evidence'):
        field = {'findings': ('statement', 'meaning', 'funds_link', 'reliability', 'unknowns'), 'sources': ('coverage',), 'evidence': ('observation',)}[section]
        for index, item in enumerate(report.get(section, [])):
            for key in field:
                value = item.get(key)
                if isinstance(value, str) and value:
                    yield f'{section}[{index}].{key}', value


    for index, source in enumerate(report.get('sources', [])):
        reason=source.get('history', {}).get('reason')
        if isinstance(reason,str) and reason:
            yield f'sources[{index}].history.reason', reason
    for index, action in enumerate(report.get('protocol_actions', [])):
        for key in ('limitations','conflicts'):
            for offset,value in enumerate(action.get(key, [])):
                if isinstance(value,str) and value:
                    yield f'protocol_actions[{index}].{key}[{offset}]',value
    for index, link in enumerate(report.get('cross_chain_links', [])):
        for offset,value in enumerate(link.get('limitations', [])):
            if isinstance(value,str) and value:
                yield f'cross_chain_links[{index}].limitations[{offset}]',value
    for index, check in enumerate(report.get('native_protocol_checks', [])):
        for offset, value in enumerate(check.get('limitations', [])):
            if isinstance(value, str) and value:
                yield f'native_protocol_checks[{index}].limitations[{offset}]', value
    research = report.get('receipt_source_research') or {}
    for key in ('limitations', 'required_documents', 'stopping_conditions'):
        for index, value in enumerate(research.get(key, [])):
            if isinstance(value, str) and value:
                yield f'receipt_source_research.{key}[{index}]', value
    for key in ('reviewed_items', 'receipt_candidates', 'candidate_prior_inflows'):
        for index, value in enumerate(research.get(key, [])):
            if isinstance(value, str) and value:
                yield f'receipt_source_research.{key}[{index}]', value
    for key in ('unresolved_branches',):
        for index, branch in enumerate(research.get(key, [])):
            for field in ('reason', 'txid'):
                value = branch.get(field) if isinstance(branch, dict) else None
                if isinstance(value, str) and value:
                    yield f'receipt_source_research.{key}[{index}].{field}', value


def missing_localizations(report, language):
    """Return the complete missing UI and narrative catalog manifest."""
    base = json.loads((CATALOGS / 'en.json').read_text(encoding='utf-8'))
    presentation = report.get('presentation') or {}
    ui = presentation.get('ui') or {}
    texts = presentation.get('text') or {}
    locale_path = CATALOGS / (language.split('-')[0].lower() + '.json')
    builtin = json.loads(locale_path.read_text(encoding='utf-8')) if locale_path.exists() else {}
    missing = []
    for key, source in base.items():
        value = ui.get(key, builtin.get(key))
        if not isinstance(value, str) or not value.strip():
            missing.append({'kind': 'ui', 'key': key, 'source': source})
    source_language = report.get('content_language', report.get('language'))
    if source_language != language:
        for path, source in _narrative_fields(report):
            if not isinstance(texts.get(source), str) or not texts[source].strip():
                missing.append({'kind': 'text', 'path': path, 'source': source})
    return missing


def catalog(report, language=None, request=None):
    language = resolve_language(language, request=request, parameter=report.get('language') or report.get('metadata', {}).get('language') or report.get('investigation', {}).get('language'))
    base = json.loads((CATALOGS / 'en.json').read_text(encoding='utf-8'))
    presentation = report.get('presentation') or {}
    if presentation.get('language') not in (None, language):
        missing = missing_localizations({**report, 'presentation': {}}, language)
        raise ValueError(f'Presentation language {presentation["language"]!r} does not match resolved language {language!r}. Missing catalog entries: ' + _format_missing(missing))
    path = CATALOGS / (language.split('-')[0].lower() + '.json')
    values = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    values.update(presentation.get('ui') or {})
    missing = [k for k in base if not isinstance(values.get(k), str) or not values[k].strip()]
    if missing:
        manifest = missing_localizations(report, language)
        raise ValueError('Localization catalog is incomplete for ' + language + ' (complete presentation.ui and presentation.text):\n' + _format_missing(manifest))
    return language, values


def _format_missing(missing):
    return '\n'.join(f"- {item['kind']} {item.get('key', item.get('path'))}: {item['source']}" for item in missing) or '(none)'


def localized_view(report, language):
    """Localize display-only text without changing observations or evidence identifiers."""
    view = copy.deepcopy(report)
    content_language = report.get('content_language', report.get('language'))
    texts = (report.get('presentation') or {}).get('text') or {}
    if content_language == language:
        return view
    missing = [item for item in missing_localizations(report, language) if item['kind'] == 'text']
    if missing:
        raise ValueError(f'Complete presentation.text narrative translations for {language}:\n' + _format_missing(missing))

    def replace(obj, key):
        if obj.get(key):
            obj[key] = texts[obj[key]]

    for key in ('summary', 'scope', 'stop_reason'):
        replace(view, key)
    for key in ('address_assessment', 'transaction_assessment'):
        replace(view[key], 'rationale')
    replace(view['source_of_funds'], 'explanation')
    for key in ('limitations', 'recommendations', 'sof_documents'):
        if key in view:
            view[key] = [texts[v] if v else v for v in view[key]]
    for finding in view['findings']:
        for key in ('statement', 'meaning', 'funds_link', 'reliability', 'unknowns'):
            replace(finding, key)
    for source in view['sources']:
        replace(source, 'coverage')
        if isinstance(source.get('history'),dict):replace(source['history'],'reason')
    for action in view.get('protocol_actions', []):
        for key in ('limitations','conflicts'):
            if key in action:action[key]=[texts[v] if v else v for v in action[key]]
    for link in view.get('cross_chain_links', []):
        if 'limitations' in link:link['limitations']=[texts[v] if v else v for v in link['limitations']]
    for check in view.get('native_protocol_checks', []):
        if 'limitations' in check:check['limitations']=[texts[v] if v else v for v in check['limitations']]
    if isinstance(view.get('receipt_source_research'), dict):
        research = view['receipt_source_research']
        for key in ('limitations', 'required_documents', 'stopping_conditions', 'reviewed_items', 'receipt_candidates', 'candidate_prior_inflows'):
            if key in research:
                research[key] = [texts[v] if isinstance(v, str) and v else v for v in research[key]]
        for key in ('unresolved_branches',):
            for branch in research.get(key, []):
                if isinstance(branch, dict):
                    for field in ('reason', 'txid'):
                        value = branch.get(field)
                        if value:
                            branch[field] = texts[value]
    for entry in view['evidence']:
        replace(entry, 'observation')
    return view


def number(value, language):
    try:
        return format_decimal(value, locale=Locale.parse(language, sep='-'), decimal_quantization=False)
    except (ValueError, TypeError, UnknownLocaleError):
        raise ValueError('Number formatting requires a supported locale tag.')


def date(value, language):
    try:
        return format_datetime(datetime.fromisoformat(value.replace('Z', '+00:00')), locale=Locale.parse(language, sep='-'))
    except (ValueError, TypeError, UnknownLocaleError):
        raise ValueError('Invalid date or unsupported date-formatting locale.')
