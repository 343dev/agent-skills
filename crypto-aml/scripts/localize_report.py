#!/usr/bin/env python3
"""Export translation tasks and apply an agent-authored localization catalog."""
import argparse
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from localization import CATALOGS, missing_localizations, resolve_language


def export_tasks(report, language):
    """Create a blank translation task. Source values and evidence IDs stay unchanged."""
    en = json.loads((CATALOGS / 'en.json').read_text(encoding='utf-8'))
    missing = missing_localizations(report, language)
    presentation = report.get('presentation') or {}
    if presentation.get('language') not in (None, language):
        presentation = {}
    existing_ui = presentation.get('ui') or {}
    existing_text = presentation.get('text') or {}
    builtin_path = CATALOGS / (language.split('-')[0].lower() + '.json')
    builtin = json.loads(builtin_path.read_text(encoding='utf-8')) if builtin_path.exists() else {}
    ui = {key: existing_ui.get(key, builtin.get(key, '')) for key in en}
    texts = {}
    if report.get('content_language', report.get('language')) != language:
        for item in missing:
            if item['kind'] == 'text':
                texts[item['source']] = existing_text.get(item['source'], '')
    return {'format': 'crypto-aml-localization-task-v1', 'language': language,
            'instructions': 'Translate only blank values. Keep source keys and source text unchanged. Do not translate evidence IDs, identifiers, numbers, classifications, or facts.',
            'ui': ui, 'text': texts, 'missing': missing}


def apply_tasks(report, task):
    """Apply translations from a task; do not modify source report data."""
    if task.get('format') != 'crypto-aml-localization-task-v1':
        raise ValueError('Unsupported localization task format.')
    language = resolve_language(parameter=task.get('language'))
    from copy import deepcopy
    current = report.get('presentation') or {}
    if current.get('language') not in (None, language):
        current = {}
    current_lang = report.get('content_language', report.get('language'))
    ui = dict(current.get('ui') or {})
    text = dict(current.get('text') or {})
    ui.update(task.get('ui') or {})
    text.update(task.get('text') or {})
    catalog = json.loads((CATALOGS / 'en.json').read_text(encoding='utf-8'))
    bad_ui = [key for key in catalog if not isinstance(ui.get(key), str) or not ui[key].strip()]
    bad_text = [] if current_lang == language else [path for path, source in _narrative(report) if not isinstance(text.get(source), str) or not text[source].strip()]
    if bad_ui or bad_text:
        rows = [f'ui {key}' for key in bad_ui] + [f'narrative {path}' for path in bad_text]
        raise ValueError('Localization is incomplete:\n- ' + '\n- '.join(rows))
    result = deepcopy(report)
    result['presentation'] = {'language': language, 'ui': ui, 'text': text}
    result.setdefault('content_language', report.get('language'))
    result['language'] = language
    return result


def _narrative(report):
    from localization import _narrative_fields
    yield from _narrative_fields(report)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    export = commands.add_parser('export', help='Export a blank translation task.')
    export.add_argument('--input', type=Path, required=True)
    export.add_argument('--language', required=True)
    export.add_argument('--output', type=Path,
                        help='New task path. Without this option, the command creates a unique task file beside the input file.')
    apply = commands.add_parser('apply', help='Apply an agent-completed translation task.')
    apply.add_argument('--input', type=Path, required=True)
    apply.add_argument('--task', type=Path, required=True)
    apply.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = json.loads(args.input.read_text(encoding='utf-8'))
        if args.command == 'export':
            result = export_tasks(report, resolve_language(args.language))
        else:
            result = apply_tasks(report, json.loads(args.task.read_text(encoding='utf-8')))
        content = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
        if args.output is None:
            stream = NamedTemporaryFile(mode='w', encoding='utf-8', dir=args.input.parent,
                                        prefix='localization-task-', suffix='.json', delete=False)
            output = Path(stream.name)
            try:
                with stream:
                    stream.write(content)
            except OSError:
                output.unlink(missing_ok=True)
                raise
        else:
            output = args.output
            with output.open('x', encoding='utf-8') as stream:
                stream.write(content)
        print(output.resolve())
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
