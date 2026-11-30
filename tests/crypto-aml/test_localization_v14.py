"""Crypto-AML v1.4 localization manifest and agent workflow tests."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from localization import catalog, localized_view, missing_localizations, resolve_language
from localize_report import apply_tasks, export_tasks
from make_demos import build
from render_report import render
from test_integrity_v17 import real_record


class LocalizationV14Tests(unittest.TestCase):
    def test_locale_precedence_and_no_default(self):
        self.assertEqual(resolve_language('pt-BR', 'ru', 'de'), 'pt-BR')
        self.assertEqual(resolve_language(None, 'ru', 'de'), 'ru')
        self.assertEqual(resolve_language(None, None, 'de'), 'de')
        with self.assertRaises(ValueError):
            resolve_language()

    def test_complete_manifest_and_agent_translation_round_trip(self):
        report = build('unknown')
        source = copy.deepcopy(report)
        task = export_tasks(report, 'es-MX')
        self.assertTrue(any(item['kind'] == 'ui' for item in task['missing']))
        self.assertTrue(any(item['kind'] == 'text' for item in task['missing']))
        for key in task['ui']:
            task['ui'][key] = 'translated ' + key
        for key in task['text']:
            task['text'][key] = 'translated narrative'
        localized = apply_tasks(report, task)
        self.assertEqual(report, source)
        self.assertEqual(localized['evidence'], source['evidence'])
        self.assertEqual(localized['presentation']['language'], 'es-MX')
        self.assertEqual(localized_view(localized, 'es-MX')['evidence'], source['evidence'])
        self.assertEqual(catalog(localized)[0], 'es-MX')

    def test_complete_missing_list_not_first_failure(self):
        report = build('unknown')
        report['language'] = 'es'
        report['content_language'] = 'en'
        missing = missing_localizations(report, 'es')
        with self.assertRaises(ValueError) as caught:
            render(report, 'es')
        message = str(caught.exception)
        self.assertIn('presentation.ui', message)
        # Narrative failure reports every source string, not only the first one.
        self.assertIn(report['summary'][:40], message)
        self.assertEqual(len([x for x in missing if x['kind'] == 'ui']), len(json.loads((ROOT / 'assets/locales/en.json').read_text())))

    def test_stale_presentation_override_reports_full_actionable_list(self):
        report = build('unknown')
        report['presentation'] = {'language': 'ru', 'ui': {}, 'text': {}}
        with self.assertRaises(ValueError) as caught:
            render(report, 'es')
        message = str(caught.exception)
        self.assertIn('title', message)
        self.assertIn('summary', message)
        self.assertIn('scope', message)

    def test_apply_requires_complete_values_and_preserves_ids(self):
        report = build('cex')
        before = copy.deepcopy(report)
        task = export_tasks(report, 'fr-CA')
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            apply_tasks(report, task)
        self.assertEqual(report, before)

    def test_cli_exports_unique_tasks_and_publishes_localized_review(self):
        def cli(script, *args):
            return subprocess.run([sys.executable, str(ROOT / 'scripts' / script), *map(str, args)],
                                  text=True, capture_output=True, check=True).stdout.strip()

        with tempfile.TemporaryDirectory() as tmp:
            case = Path(tmp)
            reviewed = case / 'reviewed.json'
            analyzed = case / 'analyzed.json'
            localized = case / 'localized.json'
            existing = case / 'localization-task.json'
            package = case / 'package'
            existing.write_bytes(b'{"language":"de"}\n')
            report = real_record()
            report['summary'] = 'Reviewed summary for this case.'
            reviewed.write_text(json.dumps(report), encoding='utf-8')
            cli('analyze.py', '--input', reviewed, '--output', analyzed)

            args = ('export', '--input', analyzed, '--language', 'de')
            first = Path(cli('localize_report.py', *args))
            task_path = Path(cli('localize_report.py', *args))
            self.assertEqual(first.parent, case.resolve())
            self.assertEqual(task_path.parent, case.resolve())
            self.assertNotEqual(first, task_path)
            self.assertEqual(first.read_bytes(), task_path.read_bytes())
            with self.assertRaises(subprocess.CalledProcessError) as error:
                cli('localize_report.py', *args, '--output', existing)
            self.assertEqual(error.exception.returncode, 2)
            self.assertEqual(existing.read_bytes(), b'{"language":"de"}\n')

            task = json.loads(task_path.read_text(encoding='utf-8'))
            self.assertIn(report['summary'], task['text'])
            task['ui'] = dict.fromkeys(task['ui'], 'Prüfung')
            task['text'] = dict.fromkeys(task['text'], 'Geprüfter Bericht')
            task_path.write_text(json.dumps(task), encoding='utf-8')
            cli('localize_report.py', 'apply', '--input', analyzed, '--task', task_path, '--output', localized)
            cli('review.py', 'validate', localized)
            cli('publish.py', '--input', localized, '--base-dir', case, '--out', package)
            cli('evidence_package.py', package)
            result = json.loads((package / 'investigation.json').read_text(encoding='utf-8'))
            self.assertEqual(result['presentation']['language'], 'de')
            self.assertEqual(result['summary'], report['summary'])
            self.assertEqual(result['evidence'], json.loads(analyzed.read_text(encoding='utf-8'))['evidence'])
            self.assertIn('Geprüfter Bericht', (package / 'report.html').read_text(encoding='utf-8'))

    def test_cli_exports_and_applies(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, task_path, output = root / 'in.json', root / 'task.json', root / 'out.json'
            source.write_text(json.dumps(build('cex')))
            cmd = [sys.executable, str(ROOT / 'scripts/localize_report.py'), 'export', '--input', str(source), '--language', 'es', '--output', str(task_path)]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            task = json.loads(task_path.read_text())
            for key in task['ui']:
                task['ui'][key] = 'T ' + key
            for key in task['text']:
                task['text'][key] = 'T narrative'
            task_path.write_text(json.dumps(task))
            cmd = [sys.executable, str(ROOT / 'scripts/localize_report.py'), 'apply', '--input', str(source), '--task', str(task_path), '--output', str(output)]
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            result = json.loads(output.read_text())
            self.assertEqual(result['presentation']['language'], 'es')
            self.assertEqual(result['evidence'], json.loads(source.read_text())['evidence'])


class PresentationReferenceTests(unittest.TestCase):
    def test_ui_keys_are_not_evidence_reference_fields(self):
        report=build('cex')
        from review import validate
        report['presentation']={'language':'en','ui':{'source_evidence_ids':'Source evidence'},'text':{}}
        self.assertEqual(validate(report),[])


if __name__ == '__main__':
    unittest.main()
