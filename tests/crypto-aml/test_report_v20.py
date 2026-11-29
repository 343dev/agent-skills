import json
import sys
import unittest
from pathlib import Path

SCRIPTS = (Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'
sys.path.insert(0, str(SCRIPTS))
from localization import catalog, missing_localizations
from render_report import esc, render, summary_routes

FIXTURE = Path(__file__).with_name('fixtures') / 'xrp-receipt-report.json'


class ReportV20Tests(unittest.TestCase):
    def test_receipt_research_renders_all_boundaries_and_documents(self):
        report = json.loads(FIXTURE.read_text())
        report['native_protocol_checks'] = []
        html = render(report, language='en', mode='diagnostic')
        for text in ('Reviewed branches', 'Unresolved branches and boundaries', 'Candidate prior inflows',
                     'Required documents', 'They do not establish continuity of funds',
                     'receipt_inputs_not_available', 'Customer acquisition or earning records'):
            self.assertIn(text, html)

    def test_native_status_is_separate_from_execution(self):
        report = json.loads(FIXTURE.read_text())
        expectations = [('matched', True, 'confirmed'), ('pending', False, 'unconfirmed'),
                        ('unavailable', True, 'unknown'), ('mismatch', False, 'unknown')]
        report['native_protocol_checks'] = [
            {'protocol_action_id': 'action-'+status, 'protocol_txid': 'protocol-'+status,
             'status': status, 'confirmed': confirmed, 'limitations': ['Limit-'+status], 'evidence_ids': []}
            for status, confirmed, _ in expectations]
        language = 'en'
        report['content_language'] = language
        _, ui = catalog(report, language)
        html = render(report, language=language, mode='diagnostic')
        for status, _, execution in expectations:
            with self.subTest(language=language, status=status):
                card = html.split('action-'+status+'</strong>', 1)[1].split('</article>', 1)[0]
                for label, value in [('protocol_reference', 'protocol-'+status),
                                     ('native_status', ui['native_status_'+status]),
                                     ('native_confirmation_status', ui['execution_'+execution])]:
                    self.assertIn('<p>'+esc(ui[label])+': '+esc(value)+'</p>', card)
                self.assertIn('<h3>'+esc(ui['limitations'])+'</h3><ul><li>Limit-'+status, card)
                self.assertNotIn('<p>'+esc(ui['txid'])+':', card)

    def test_summary_selects_confirmed_subject_edges_without_altering_full_record(self):
        flows = [{'id': str(i), 'txid': 'subject' if i < 8 else 'other', 'relation': 'onchain',
                  'confirmed': i != 0, 'evidence_ids': ['material'] if i == 1 else [],
                  'from': 'a', 'to': 'b', 'time': str(i)} for i in range(10)]
        report = {'subject': 'subject', 'findings': [{'epistemic': 'fact', 'material': True,
                                                      'evidence_ids': ['material']}]}
        before = json.dumps(flows)
        self.assertEqual([f['id'] for f in summary_routes(report, flows, [])], ['1', '7', '6', '5', '4'])
        self.assertEqual(json.dumps(flows), before)

    def test_locales_have_v20_status_and_research_labels(self):
        language = 'en'
        report = {'language': language}
        _, ui = catalog(report, language)
        for key in ('reviewed_branches', 'unresolved_boundaries', 'candidate_prior_inflows',
                    'required_documents', 'candidate_inflows_not_continuity', 'native_status_matched'):
            self.assertTrue(ui[key], (language, key))

    def test_missing_and_empty_research_fields_render_safely(self):
        report = json.loads(FIXTURE.read_text())
        report['receipt_source_research'] = {'status': 'unknown', 'reviewed_items': [], 'unresolved_branches': [],
                                             'candidate_prior_inflows': [], 'required_documents': [], 'limitations': []}
        html = render(report, language='en', mode='diagnostic')
        self.assertIn('Unknown / not checked', html)
        self.assertNotIn('Reviewed branches</h3>', html)

    def test_translation_manifest_extracts_new_dynamic_prose(self):
        report = {'content_language': 'en', 'receipt_source_research': {
            'required_documents': ['Record one'], 'unresolved_branches': [{'reason': 'Missing source'}]}}
        missing = missing_localizations(report, 'ru')
        paths = {item['path'] for item in missing if item['kind'] == 'text'}
        self.assertIn('receipt_source_research.required_documents[0]', paths)
        self.assertIn('receipt_source_research.unresolved_branches[0].reason', paths)


if __name__ == '__main__':
    unittest.main()
