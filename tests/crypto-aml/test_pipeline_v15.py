"""Fixture-only pipeline acceptance and evidence guardrail tests."""
import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'))
from make_demos import build
from make_v15_demo import build as continuity
from analyze import analyze
from review import validate
from render_report import render


class PipelineV15Tests(unittest.TestCase):
    def check_report(self, report):
        result = analyze(report)
        self.assertEqual(validate(result), [])
        # JSON round trip must preserve the validated result.
        result = json.loads(json.dumps(result))
        html = render(result)
        data = json.loads(html.split('<script id="dataset" type="application/json">')[1].split('</script>')[0])
        ids = [node['id'] for node in data['nodes']]
        self.assertEqual(len(ids), len(set(ids)))
        known = set(ids)
        self.assertTrue(all(edge['from'] in known and edge['to'] in known for edge in data['flows']))
        evidence = {e['id'] for e in result['evidence']}
        self.assertTrue(all(set(f['evidence_ids']) <= evidence for f in result['findings']))
        return result, data

    def test_a_simple_wallet(self):
        self.check_report(build('low'))

    def test_b_evidence_backed_risk(self):
        result, _ = self.check_report(build('high'))
        self.assertTrue(any(f.get('severity') == 'HIGH' for f in result['findings']))
        # A fixture label without the reviewed continuity gates cannot set overall risk.
        self.assertEqual(result['address_assessment']['risk'], 'UNKNOWN')

    def test_c_cex_boundary(self):
        result, _ = self.check_report(build('cex'))
        self.assertEqual(result['address_assessment']['risk'], 'UNKNOWN')
        self.assertTrue(all(e.get('continuity') != 'confirmed' for e in result['exposures'] if e.get('service_boundary')))

    def test_d_cross_chain_continuity(self):
        _, data = self.check_report(continuity())
        dest = 'address:bitcoin-mainnet:DEMO-BTC-RECIPIENT'
        inbound = [f for f in data['flows'] if f['to'] == dest]
        onward = [f for f in data['flows'] if f['from'] == dest]
        self.assertTrue(inbound and onward)
        self.assertTrue(any(n['kind'] == 'protocol_action' for n in data['nodes']))

    def test_e_streaming_one_action(self):
        report = continuity()
        action = report['protocol_actions'][0]
        action['out'].append({**copy.deepcopy(action['out'][0]), 'txID': 'd'*64})
        from protocol_evidence import action_links
        action_links(report)
        _, data = self.check_report(report)
        self.assertEqual(len([n for n in data['nodes'] if n['kind'] == 'protocol_action']), 1)
        self.assertEqual(len({f['txid'] for f in data['flows'] if f.get('cross_chain')}), 3)

    def test_f_incomplete_unknown(self):
        report = build('unknown')
        report['protocol_coverage'] = {'status': 'partial', 'requests': 1, 'budget': 1}
        result, _ = self.check_report(report)
        self.assertEqual(result['address_assessment']['risk'], 'UNKNOWN')

    def test_dangling_evidence_and_network_mismatch(self):
        report = continuity()
        report['findings'].append({'id': 'bad', 'epistemic': 'fact', 'statement': 'Unsupported', 'evidence_ids': ['missing']})
        self.assertTrue(any('evidence' in e.lower() for e in validate(report)))
        report = continuity()
        report['nodes'][1]['chain'] = 'litecoin-mainnet'
        self.assertTrue(any('identity' in e.lower() for e in validate(report)))


if __name__ == '__main__':
    unittest.main()
