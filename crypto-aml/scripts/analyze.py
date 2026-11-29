"""Transparent scope-specific policy over reviewed findings, never raw labels.

Input judgements (materiality, corroboration, gates) are evidence-backed reviewer
assertions. This module cannot authenticate documents or determine legal duties.
"""
from copy import deepcopy
from review import GATES, validate


def classify(report, assessment_name):
    assessment = report[assessment_name]
    if not assessment['assessed']:
        return {'risk':'UNKNOWN','confidence':'NOT_ASSESSABLE','rationale':'The subject is outside the review scope.','evidence_ids':[]}
    relevant = [f for f in report['findings'] if f.get('assessment') == assessment_name and f.get('resolved') is not True]
    facts = [f for f in relevant if f['epistemic'] == 'fact' and f.get('corroborated') is True and f.get('evidence_ids')]
    critical = [f for f in facts if f.get('severity') == 'CRITICAL' and f.get('subject_identifier_match') is True
                and report['sanctions']['status'] == 'identifier_match' and report['sanctions'].get('regimes_checked')
                and report['sanctions'].get('list_as_of') and f.get('network_applicability_reviewed') is True]
    high = [f for f in facts if f.get('severity') in ('HIGH','CRITICAL') and f.get('material') is True
            and f.get('fund_continuity') == 'confirmed' and not f.get('unresolved_boundary')]
    if critical or high:
        selected = critical or high
        return {'risk':'CRITICAL' if critical else 'HIGH','confidence':'HIGH',
                'rationale':'Confirmed relevant factors require legal/enhanced review. Gaps in other data do not negate this signal; owner guilt is not established.',
                'evidence_ids':sorted({e for f in selected for e in f['evidence_ids']})}
    if assessment_name == 'address_assessment':
        from sanctions_identity import exact_subject_records
        official = exact_subject_records(report)
        if official:
            return {'risk': 'HIGH', 'confidence': 'HIGH',
                    'rationale': 'The official OFAC snapshot lists this exact address for this network. This dated result requires sanctions review. Current legal applicability and economic source are separate.',
                    'evidence_ids': sorted({eid for _, eid in official})}
    gates=assessment.get('gates',{})
    # Missing essential scope/flow data takes priority over a moderate guess.
    if gates.get('adequate_scope') is not True or gates.get('relevant_flows_reviewed') is not True:
        return {'risk':'UNKNOWN','confidence':'NOT_ASSESSABLE','rationale':'Insufficient subject coverage or review of relevant flows.','evidence_ids':[]}
    medium = [f for f in relevant if f.get('severity') == 'MEDIUM' and f.get('evidence_ids') and f['epistemic'] in ('fact','probable')]
    if medium:
        return {'risk':'MEDIUM','confidence':'MEDIUM','rationale':'The dataset is sufficient for a limited assessment but contains relevant unresolved factors; their significance requires further review.',
                'evidence_ids':sorted({e for f in medium for e in f['evidence_ids']})}
    if (set(gates)==GATES and all(v is True for v in gates.values()) and
        report['sanctions']['status']=='no_match_in_checked_dataset' and
        report['source_of_funds']['status']=='substantiated' and
        not any(f.get('severity') in ('MEDIUM','HIGH','CRITICAL') for f in relevant)):
        return {'risk':'LOW','confidence':'HIGH','rationale':'Within the agreed scope, the economic source and relevant flows are substantiated, current applicable checks are complete, and no material unresolved factors remain. This does not guarantee legality or acceptance of funds.',
                'evidence_ids':assessment['evidence_ids']}
    return {'risk':'UNKNOWN','confidence':'NOT_ASSESSABLE','rationale':'Observations are available, but the necessary basis for a reliable assessment is insufficient.','evidence_ids':[]}


def main():
    import argparse
    import json
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    try:
        result = analyze(json.loads(args.input.read_text(encoding='utf-8')))
        with args.output.open('x', encoding='utf-8') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    except (OSError, TypeError, ValueError, KeyError) as error:
        parser.exit(2, str(error) + '\n')


def analyze(report):
    result=deepcopy(report)
    from identity import canonicalize_report
    canonicalize_report(result)
    from investigation_record import finalize_checks
    finalize_checks(result)
    for name in ('address_assessment','transaction_assessment'):
        result[name].update(classify(result,name))
    from visual_analysis import enrich
    result=enrich(result)
    if result.get('investigation'):
        from semantic import summary_claims
        result['summary_claims'] = summary_claims(result)
    errors=validate(result)
    if errors:
        raise ValueError('Analysis failed consistency checks: '+'; '.join(errors))
    return result


if __name__ == '__main__':
    main()
