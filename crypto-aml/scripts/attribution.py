"""Opt-in provider intelligence. Provider claims never establish criminal conduct."""
import hashlib
import json
import re
import os
import time
from pathlib import Path
from collect import fetch, utc_now

CHAINS={'ethereum':1,'polygon':137,'arbitrum':42161,'optimism':10,'base':8453}
_LAST_REQUEST = 0.0
FLAGS={'phishing_activities':'fraud','honeypot_related_address':'fraud','stealing_attack':'stolen_funds',
       'mixer':'mixers','sanctioned':'sanctions','blacklist_doubt':'patterns',
       'money_laundering':'high_risk_services','cybercrime':'high_risk_services'}


def normalize_goplus(payload, address, chain, source_id, evidence_id, retrieved_at):
    if not isinstance(payload,dict) or payload.get('code') != 1 or not isinstance(payload.get('result'),dict):
        raise ValueError('GoPlus returned an error or an invalid response.')
    result=payload['result']
    findings=[]
    for flag,category in FLAGS.items():
        value=result.get(flag)
        if value not in (None,'0','1'):
            raise ValueError('Unexpected GoPlus flag value.')
        if value=='1':
            findings.append({'address':address,'chain':chain,'category':category,'label':flag,
                             'source_id':source_id,'evidence_ids':[evidence_id],'retrieved_at':retrieved_at,
                             'checked_at':retrieved_at,'verification':'provider_claim','precision':'exact_queried_identifier',
                             'confidence':'LOW','risk_type':category,'independent_verification':'not_performed',
                             'provider_data_source':result.get('data_source',''),
                             'limitations':'Provider label, not independent confirmation, ownership proof or evidence of a crime. A zero flag is not clearance.'})
    return findings


def screen_goplus(report, directory, address, chain, fetcher=fetch, source_id='GOPLUS', *, force=False, cache_ttl=300):
    if chain not in CHAINS or not re.fullmatch(r'0x[0-9a-fA-F]{40}',address):
        raise ValueError('GoPlus requires an explicit supported EVM chain and public address.')
    from identity import canonical_address
    identity = canonical_address(chain, address)
    params = {'chain_id': CHAINS[chain]}
    from identity import network_identity
    cache_key = {'provider': 'GoPlus', 'network': network_identity(chain),
                 'address': identity, 'screening_type': 'address_security', 'params': params}
    cache_key_text = json.dumps(cache_key, sort_keys=True, separators=(',', ':'))
    now = time.time()
    for cached_source in report.get('sources', []):
        if cached_source.get('goplus_cache_key') != cache_key_text or cached_source.get('status') != 'ok':
            continue
        try:
            age = now - float(cached_source['goplus_cached_at'])
        except (KeyError, ValueError, TypeError):
            continue
        if not force and 0 <= age <= cache_ttl:
            return cached_source
    used_source_ids = {item.get('id') for item in report.get('sources', [])}
    if source_id in used_source_ids:
        base_source_id = source_id
        suffix = 2
        while f'{base_source_id}-{suffix}' in used_source_ids:
            suffix += 1
        source_id = f'{base_source_id}-{suffix}'
    directory=Path(directory);directory.mkdir(exist_ok=False)
    url=f'https://api.gopluslabs.io/api/v1/address_security/{address}?chain_id={CHAINS[chain]}'
    global _LAST_REQUEST
    delay = max(0, 1.1 - (time.monotonic() - _LAST_REQUEST))
    if delay:
        time.sleep(delay)
    token = os.environ.get('GOPLUS_ACCESS_TOKEN')
    try:
        body,source=fetcher(url, headers={'Authorization': 'Bearer ' + token}) if token else fetcher(url)
    finally:
        _LAST_REQUEST = time.monotonic()
    source.update(id=source_id,coverage='Subject identifier only; provider security labels, not full AML, legal attribution or proof of absence of risk.')
    try:
        if body is None:raise ValueError('GoPlus unavailable.')
        (directory/'raw.json').write_bytes(body)
        digest=hashlib.sha256(body).hexdigest()
        source.update(artifact='raw.json',sha256=digest)
        evidence_id=source_id+'-CHECK'
        rows=normalize_goplus(json.loads(body),address,chain,source_id,evidence_id,source['retrieved_at'])
        findings = report.setdefault('attribution_findings', [])
        known_rows = {(row.get('canonical_identity'), row.get('label')): row for row in findings}
        report['evidence'] = report.setdefault('evidence', [])
        if not any(item.get('id') == evidence_id for item in report['evidence']):
            report['evidence'].append({'id':evidence_id,'source_id':source_id,'kind':'provider_intelligence',
                                      'locator':(directory/'raw.json').resolve().as_uri(),'artifact_sha256':digest,
                                      'observed_at':source['retrieved_at'],
                                      'semantic': {'subjects': [{'object': address, 'network': chain}],
                                                   'verification': 'provider_claim',
                                                   'limitations': ['Provider label only. No economic provenance proof.']},
                                      'observation':f'GoPlus returned {len(rows)} adverse provider flags for the queried identifier. Zero flags do not establish low risk.'})
        from identity import canonical_address
        account_id = canonical_address(chain, address)
        known = {n['id'] for n in report.get('nodes', [])}
        for i,row in enumerate(rows):
            row.update(node_id=account_id, canonical_identity=account_id, provider='GoPlus',
                       source_reference=url, source_family='unknown', attribution_type='provider_attribution',
                       exposure_type='provider_attributed_association')
            key = (account_id, row['label'])
            if key not in known_rows:
                findings.append(row)
                known_rows[key] = row
            elif evidence_id not in known_rows[key].setdefault('evidence_ids', []):
                known_rows[key]['evidence_ids'].append(evidence_id)
            finding = next((item for item in report.setdefault('findings', [])
                            if item.get('statement') == 'GoPlus provider flag: ' + row['label']
                            and account_id in item.get('node_ids', [])), None)
            if finding is None:
                finding_id = f'{source_id}-{i}'
                report['findings'].append({'id':finding_id,'epistemic':'probable','severity':'info','category':row['category'],
                                           'statement':'GoPlus provider flag: '+row['label'],
                                           'meaning':row['limitations'],'evidence_ids':[evidence_id],
                                           'node_ids':[account_id] if account_id in known else []})
            elif evidence_id not in finding.setdefault('evidence_ids', []):
                finding['evidence_ids'].append(evidence_id)
        source['status']='ok'
    except (ValueError,TypeError,KeyError) as error:
        source.update(status='unavailable',error=source.get('error') or str(error))
    source['goplus_cache_key'] = cache_key_text
    if source.get('status') == 'ok':
        source['goplus_cached_at'] = time.time()
    report['sources'].append(source)
    report['limitations'].append('GoPlus labels are provider claims. Coverage, false positives and publication delays are not quantified; provider screening does not replace sanctions or economic-source review.')
    (directory/'source.json').write_text(json.dumps(source,indent=2)+'\n')
    return source
