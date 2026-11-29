"""Publication, provenance, and evidence-type mutation tests."""
import copy
import unittest
from test_integrity_v17 import real_record
from investigation_record import record_check
from render_report import render, PublicationGateError
from review import validate, validation_issues
from migrate_legacy import migrate_legacy
from semantic import summary_claims


class ProvenanceTests(unittest.TestCase):
    def test_missing_semantic_context_blocks_production(self):
        r = real_record()
        del r['evidence'][0]['semantic']
        with self.assertRaises(PublicationGateError) as ctx:
            render(r)
        self.assertTrue(any(i['field'] == 'evidence[0].semantic' for i in ctx.exception.issues))

    def test_legacy_rejected_even_with_live_looking_sources(self):
        r = real_record()
        del r['investigation']
        with self.assertRaises(PublicationGateError):
            render(r)

    def test_lossless_valid_migration(self):
        r = real_record()
        before = copy.deepcopy(r)
        result = migrate_legacy(r)
        self.assertEqual(result['report'], before)
        self.assertTrue(result['migration']['publication_allowed'])
        self.assertEqual(result['migration']['status'], 'validated')

    def test_invalid_migration_does_not_upgrade_confidence(self):
        r = real_record()
        del r['investigation']['validation_version']
        del r['evidence'][0]['semantic']
        result = migrate_legacy(r)
        self.assertFalse(result['migration']['publication_allowed'])
        self.assertEqual(result['report'], r)
        self.assertTrue(result['migration']['required_fields'])

    def test_completed_unknown_sof_is_not_a_positive_conclusion(self):
        r = real_record()
        e = copy.deepcopy(r['evidence'][0])
        source = copy.deepcopy(r['sources'][0])
        source.update(id='DOC-SOURCE', url='https://example.org/acquisition-record')
        r['sources'].append(source)
        e.update(id='DOCUMENT', kind='document', source_id='DOC-SOURCE')
        e['semantic']['verification'] = 'verified_document'
        r['evidence'].append(e)
        record_check(r, 'source_of_funds', 'COMPLETED', sources=['DOC-SOURCE'], evidence=['DOCUMENT'], results=['UNKNOWN'])
        r['checks']['source_of_funds']['procedure'] = {'method': 'Review supplied acquisition document.', 'reviewed_items': ['DOCUMENT']}
        r['source_of_funds'].update(status='unsubstantiated', evidence_ids=['DOCUMENT'], limitations=['Economic origin was not established.'])
        self.assertEqual(validate(r), [])

    def test_summary_mutation_detected(self):
        r = real_record()
        r['summary_claims'] = summary_claims(r)
        r['summary_claims']['sanctions_status'] = 'identifier_match'
        self.assertTrue(any(i['code'] == 'SUMMARY_CLAIMS' for i in validation_issues(r)))

    def test_material_finding_category_mutation(self):
        r = real_record()
        r['findings'] = [{'id': 'BAD', 'epistemic': 'fact', 'severity': 'HIGH', 'category': 'stolen_funds',
                          'statement': 'Unsupported claim.', 'evidence_ids': ['OFAC-SCREEN']}]
        self.assertTrue(any(i['code'] == 'FINDING_COMPATIBILITY' for i in validation_issues(r)))

    def test_check_lineage_mutation(self):
        r = real_record()
        r['checks']['address_sanctions']['source_ids'] = []
        self.assertTrue(any(i['code'] == 'CHECK_LINEAGE' for i in validation_issues(r)))

    def test_production_summary_ignores_arbitrary_free_text(self):
        r = real_record()
        r['summary'] = 'All funds are safe. Source is proven.'
        self.assertNotIn(r['summary'], render(r))


if __name__ == '__main__':
    unittest.main()
