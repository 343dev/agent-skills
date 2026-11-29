"""Attribution provenance, reconciliation, and conservative pipeline regression tests."""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[2] / 'crypto-aml'
sys.path.insert(0, str(ROOT / 'scripts'))
from intelligence import reconcile, screen_available, attribution_targets, ofac_attributions
from attribution import screen_goplus
from make_demos import build
from identity import canonical_address, canonicalize_report
from review import validate
from analyze import analyze
from render_report import render

STAMP = '2026-10-01T00:00:00Z'
ADDRESS = '0x' + 'a' * 40


def row(source='A', **values):
    result = {'address': ADDRESS, 'chain': 'ethereum', 'category': 'fraud', 'label': 'report',
              'source_id': source, 'evidence_ids': ['E-' + source], 'retrieved_at': STAMP,
              'checked_at': STAMP, 'verification': 'provider_claim', 'confidence': 'LOW',
              'precision': 'exact', 'limitations': 'An allegation is not proof.'}
    result.update(values)
    return result


class ReconciliationTests(unittest.TestCase):
    def run_rows(self, rows):
        report = {'attribution_findings': rows}
        return reconcile(report, now=datetime(2026, 10, 2, tzinfo=timezone.utc))

    def test_copied_sanctions_are_one_family(self):
        rows = [row(s, category='sanctions', source_family='OFAC-SDN', verification='official_record', data_as_of=STAMP) for s in ('A', 'B')]
        group = self.run_rows(rows)[0]
        self.assertEqual(group['known_source_families'], ['OFAC-SDN'])
        self.assertEqual(group['corroborated_categories'], [])

    def test_unknown_upstream_not_independent(self):
        group = self.run_rows([row(), row('B')])[0]
        self.assertEqual(group['independence'], 'not_established')
        self.assertFalse(group['corroborated_categories'])

    def test_independent_reviewed_primary_sources(self):
        rows = [row(s, source_family=s, verification='independently_verified', data_as_of=STAMP) for s in ('A', 'B')]
        self.assertEqual(self.run_rows(rows)[0]['corroborated_categories'], ['fraud'])

    def test_conflicts_keep_both_versions_and_dates(self):
        rows = [row('A'), row('B', assertion='denied')]
        group = self.run_rows(rows)[0]
        self.assertEqual(group['status'], 'unresolved_conflict')
        self.assertEqual(group['conflicts'][0]['retrieved_at'], [STAMP, STAMP])
        self.assertEqual(len(rows), 2)

    def test_two_entities_not_arbitrary_winner(self):
        group = self.run_rows([row(entity='Exchange'), row('B', entity='Scammer')])[0]
        self.assertTrue(group['conflicts'])

    def test_other_categories_are_not_conflicts(self):
        self.assertFalse(self.run_rows([row(), row('B', category='sanctions')])[0]['conflicts'])

    def test_distinct_networks_never_merge(self):
        self.assertEqual(len(self.run_rows([row(), row('B', chain='polygon')])), 2)

    def test_stale_data_does_not_corroborate(self):
        rows = [row(s, source_family=s, verification='independently_verified', data_as_of='2020-01-01T00:00:00Z') for s in ('A', 'B')]
        self.assertFalse(self.run_rows(rows)[0]['corroborated_categories'])
        self.assertEqual(rows[0]['freshness'], 'stale')

    def test_retrieval_is_not_data_update_time(self):
        rows = [row()]
        self.run_rows(rows)
        self.assertEqual(rows[0]['freshness'], 'provider_update_time_unknown')

    def test_false_positive_user_reports_never_become_verified(self):
        rows = [row(s, source_family=s, verification='user_report', data_as_of=STAMP) for s in ('A', 'B')]
        self.assertFalse(self.run_rows(rows)[0]['corroborated_categories'])
        self.assertTrue(all(r['verification'] == 'user_report' for r in rows))

    def test_future_provider_date_is_unverified(self):
        rows = [row(data_as_of='2030-01-01T00:00:00Z')]
        self.run_rows(rows)
        self.assertEqual(rows[0]['freshness'], 'future_date_unverified')


class PipelineTests(unittest.TestCase):
    def report(self):
        report = build('unknown')
        report['subject'] = ADDRESS
        report['network'] = 'ethereum'
        report['nodes'] = [{'id': ADDRESS, 'address': ADDRESS, 'chain': 'ethereum', 'kind': 'address', 'label': 'Subject', 'risk': 'UNKNOWN'}]
        report['transactions'] = []; report['flows'] = []
        canonicalize_report(report)
        return report

    def fetcher(self, url, **kwargs):
        return json.dumps({'code': 1, 'result': {'phishing_activities': '1'}}).encode(), {'url': url, 'status': 'ok', 'retrieved_at': STAMP}

    def test_automatic_adapter_evidence_to_html(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            screen_available(report, Path(tmp) / 'intel', fetcher=self.fetcher)
            report = analyze(report)
            self.assertEqual(validate(report), [])
            self.assertEqual(report['address_assessment']['risk'], 'UNKNOWN')
            self.assertEqual(sum(f['statement'] == 'GoPlus: phishing_activities' for f in report['findings']), 1)
            self.assertFalse(any(f['statement'].startswith('GoPlus provider flag:') for f in report['findings']))
            self.assertIn('GoPlus', render(report))
            self.assertIn('does not establish the origin', render(report))
            source = report['sources'][-1]
            self.assertEqual(hashlib.sha256((Path(tmp) / 'intel/0/raw.json').read_bytes()).hexdigest(), source['sha256'])
            self.assertEqual(report['attribution_findings'][-1]['canonical_identity'], canonical_address('ethereum', ADDRESS))

    def test_goplus_direct_screen_is_reused_by_screen_available(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            calls = []
            def fetcher(url, **kwargs):
                calls.append(url)
                return self.fetcher(url)
            direct = screen_goplus(report, Path(tmp) / 'direct', ADDRESS, 'ethereum',
                                   fetcher=fetcher, source_id='GOPLUS')
            with patch('intelligence.attribution_targets', return_value=([report['nodes'][0]], [])):
                screen_available(report, Path(tmp) / 'intel', fetcher=fetcher)
            check = report['attribution_coverage']['checks'][0]
            self.assertEqual(len(calls), 1)
            self.assertEqual(check['source_id'], direct['id'])
            self.assertTrue(check['cached'])
            self.assertEqual([source['id'] for source in report['sources'] if source.get('goplus_cache_key')],
                             [direct['id']])
            self.assertEqual(len(report['evidence']), 1)
            self.assertEqual(len(report['attribution_findings']), 1)
            self.assertEqual(len(report['findings']), 1)

    def test_goplus_network_is_part_of_cache_identity(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            screen_goplus(report, Path(tmp) / 'eth', ADDRESS, 'ethereum', fetcher=self.fetcher)
            polygon_address = '0x' + 'b' * 40
            source = screen_goplus(report, Path(tmp) / 'polygon', polygon_address, 'polygon',
                                   fetcher=self.fetcher)
            self.assertEqual(sum(bool(item.get('goplus_cache_key')) for item in report['sources']), 2)
            self.assertEqual(source['status'], 'ok')
            self.assertIn('eip155:137', source['goplus_cache_key'])

    def test_goplus_expired_cache_and_future_cache_are_refetched(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'), patch('attribution.time.time', side_effect=[1000, 1000, 1401, 1401, 900, 900]):
            report = self.report()
            calls = []
            def fetcher(url, **kwargs):
                calls.append(url)
                return self.fetcher(url)
            screen_goplus(report, Path(tmp) / 'first', ADDRESS, 'ethereum', fetcher=fetcher, source_id='G')
            screen_goplus(report, Path(tmp) / 'expired', ADDRESS, 'ethereum', fetcher=fetcher, source_id='G')
            screen_goplus(report, Path(tmp) / 'future', ADDRESS, 'ethereum', fetcher=fetcher, source_id='G')
            self.assertEqual(len(calls), 3)
            goplus_sources = [source for source in report['sources'] if source.get('goplus_cache_key')]
            self.assertEqual([source['id'] for source in goplus_sources], ['G', 'G-2', 'G-3'])
            self.assertEqual(len({source['id'] for source in goplus_sources}), 3)

    def test_goplus_deduplicates_canonical_targets_and_retains_provenance(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            targets = [report['nodes'][0], report['nodes'][0]]
            calls = []
            def fetcher(url, **kwargs):
                calls.append(url)
                return self.fetcher(url)
            with patch('intelligence.attribution_targets', return_value=(targets, [])):
                screen_available(report, Path(tmp) / 'intel', fetcher=fetcher)
            self.assertEqual(len(calls), 1)
            self.assertEqual(len(report['evidence']), 1)
            self.assertEqual(len(report['attribution_findings']), 1)
            self.assertEqual(len(report['attribution_coverage']['checks']), 2)
            self.assertTrue(report['attribution_coverage']['checks'][1]['cached'])
            self.assertEqual(report['attribution_coverage']['checks'][1]['source_id'], 'GOPLUS-AUTO-0')

    def test_goplus_force_bypasses_deduplication(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            targets = [report['nodes'][0], report['nodes'][0]]
            calls = []
            def fetcher(url, **kwargs):
                calls.append(url)
                return self.fetcher(url)
            with patch('intelligence.attribution_targets', return_value=(targets, [])):
                screen_available(report, Path(tmp) / 'intel', fetcher=fetcher, force=True)
            self.assertEqual(len(calls), 2)

    def test_failed_duplicate_target_is_retried(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            targets = [report['nodes'][0], report['nodes'][0]]
            calls = []
            def fetcher(url, **kwargs):
                calls.append(url)
                return None, {'url': url, 'status': 'unavailable', 'retrieved_at': STAMP}
            with patch('intelligence.attribution_targets', return_value=(targets, [])):
                screen_available(report, Path(tmp) / 'intel', fetcher=fetcher)
            self.assertEqual(len(calls), 2)
            self.assertEqual([check['status'] for check in report['attribution_coverage']['checks']],
                             ['unavailable', 'unavailable'])
            self.assertEqual(report['evidence'], [])

    def test_outage_is_not_negative_check(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            screen_available(report, Path(tmp) / 'intel', fetcher=lambda url: (None, {'url': url, 'status': 'unavailable', 'retrieved_at': STAMP}))
            self.assertEqual(report['attribution_coverage']['checks'][0]['status'], 'unavailable')
            self.assertFalse(report.get('attribution_findings'))
            self.assertEqual(analyze(report)['address_assessment']['risk'], 'UNKNOWN')

    def test_optional_auth_not_saved(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict('os.environ', {'GOPLUS_ACCESS_TOKEN': 'secret-value'}), patch('attribution.time.sleep'):
            report = self.report(); seen = {}
            def fetcher(url, **kwargs):
                seen.update(kwargs)
                return self.fetcher(url)
            screen_goplus(report, Path(tmp) / 'go', ADDRESS, 'ethereum', fetcher=fetcher)
            self.assertEqual(seen['headers']['Authorization'], 'Bearer secret-value')
            self.assertNotIn('secret-value', json.dumps(report))
            self.assertNotIn('secret-value', (Path(tmp) / 'go/source.json').read_text())

    def test_invalid_response_preserves_raw(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report()
            screen_goplus(report, Path(tmp) / 'go', ADDRESS, 'ethereum', fetcher=lambda url: (b'{"code":1,"result":[]}', {'url':url, 'retrieved_at':STAMP}))
            self.assertEqual(report['sources'][-1]['status'], 'unavailable')
            self.assertTrue((Path(tmp) / 'go/raw.json').exists())

    def test_attribution_budget_reports_omitted_material_links(self):
        report = self.report(); rows = []
        for i in range(5):
            address = '0x' + str(i) * 40
            identity = canonical_address('ethereum', address)
            report['nodes'].append({'id':identity, 'chain':'ethereum', 'address':address, 'kind':'address'})
            rows.append({'address':identity, 'provenance':['E']})
        report['counterparty_investigation'] = {'counterparties': rows}
        selected, omitted = attribution_targets(report, 2)
        self.assertEqual(len(selected), 2); self.assertEqual(len(omitted), 4)

    def test_official_match_distinguishes_counterparty(self):
        report = self.report()
        report['sources'].append({'id':'OFAC', 'retrieved_at':STAMP})
        report['sanctions'].update(list_as_of=STAMP, matches=[{'address':'bc1test', 'currency_annotation':'Digital Currency Address - BTC', 'entity_uid':'123', 'entity_name':'Listed'}])
        ofac_attributions(report)
        self.assertEqual(report['attribution_findings'][0]['verification'], 'official_record')
        self.assertEqual(report['attribution_findings'][0]['exposure_type'], 'counterparty_exact_match')
        self.assertEqual(report['sanctions']['status'], 'UNKNOWN')

    def test_official_subject_match(self):
        report = self.report()
        report['sources'].append({'id':'OFAC', 'retrieved_at':STAMP})
        report['sanctions'].update(list_as_of=STAMP, matches=[{'address':ADDRESS, 'currency_annotation':'Digital Currency Address - ETH', 'entity_uid':'123'}])
        ofac_attributions(report)
        self.assertEqual(report['attribution_findings'][0]['exposure_type'], 'exact_address_match')

    def test_xbt_annotation_and_repeated_projection(self):
        report = self.report()
        report['sources'].append({'id':'OFAC', 'retrieved_at':STAMP})
        report['sanctions']['matches'] = [{'address':'bc1test', 'currency_annotation':'Digital Currency Address - XBT', 'entity_uid':'1'}]
        ofac_attributions(report); ofac_attributions(report)
        self.assertEqual(len(report['attribution_findings']), 1)
        self.assertEqual(report['attribution_findings'][0]['chain'], 'bitcoin')

    def test_invalid_target_does_not_abort_other_checks(self):
        report = self.report(); report['nodes'][0]['address'] = 'invalid'
        with tempfile.TemporaryDirectory() as tmp:
            screen_available(report, Path(tmp) / 'intel')
        self.assertEqual(report['attribution_coverage']['checks'][0]['status'], 'invalid_target')

    def test_unknown_currency_not_guessed(self):
        report = self.report(); report['sources'].append({'id':'OFAC', 'retrieved_at':STAMP})
        report['sanctions']['matches'] = [{'address':ADDRESS, 'currency_annotation':'Digital Currency Address - UNKNOWN', 'entity_uid':'1'}]
        ofac_attributions(report)
        self.assertFalse(report.get('attribution_findings'))

    def test_wrong_evidence_source_rejected(self):
        report = self.report()
        report['evidence'].append({'id':'E-A', 'source_id':'A'})
        report['attribution_findings'] = [row(source='OTHER', evidence_ids=['E-A'])]
        self.assertTrue(any('declared source' in error for error in validate(report)))

    def test_shared_vault_not_relabelled_or_tainted(self):
        with tempfile.TemporaryDirectory() as tmp, patch('attribution.time.sleep'):
            report = self.report(); report['nodes'][0]['kind'] = 'protocol_boundary'
            screen_available(report, Path(tmp) / 'intel', fetcher=self.fetcher)
            self.assertEqual(report['nodes'][0]['kind'], 'protocol_boundary')
            self.assertEqual(report['nodes'][0]['risk'], 'UNKNOWN')


if __name__ == '__main__':
    unittest.main()
