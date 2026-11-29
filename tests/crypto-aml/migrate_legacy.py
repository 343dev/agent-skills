"""Classify legacy reports without inventing acquisition or investigation facts."""
from copy import deepcopy


def migrate_legacy(report):
    """Return an explicit, lossless migration envelope for a legacy report.

    This operation does not upgrade a legacy record to production-ready v1.8.
    It preserves the source unchanged and reports the fields that require real
    evidence from an investigator.
    """
    if not isinstance(report, dict):
        raise TypeError('Legacy report must be a JSON object.')
    original = deepcopy(report)
    missing = []
    if not isinstance(original.get('investigation'), dict):
        missing.append('investigation')
    if not isinstance(original.get('checks'), dict):
        missing.append('checks')
    from render_report import publication_issues
    from review import validation_issues
    validation = [i for i in validation_issues(original) if i['severity'] == 'ERROR']
    publication = publication_issues(original)
    detailed_missing = sorted({i['field'] for i in publication + validation})
    return {
        'migration': {
            'status': 'requires_investigator_input' if missing or publication or validation else 'validated',
            'publication_allowed': not (publication or validation),
            'required_fields': detailed_missing,
            'validation_issues': validation + publication,
            'from_schema_version': original.get('schema_version'),
            'target_schema_version': '1',
            'missing_fields': missing,
            'issues': [
                {'severity': 'WARNING', 'code': 'LEGACY_PROVENANCE_NOT_INFERRED',
                 'field': 'investigation', 'evidence_ids': [],
                 'message': 'Acquisition provenance was not present and was not created.'},
                {'severity': 'WARNING', 'code': 'LEGACY_CHECKS_NOT_INFERRED',
                 'field': 'checks', 'evidence_ids': [],
                 'message': 'Check outcomes were not present and were not created.'}
            ] if missing else []
        },
        'report': original
    }
