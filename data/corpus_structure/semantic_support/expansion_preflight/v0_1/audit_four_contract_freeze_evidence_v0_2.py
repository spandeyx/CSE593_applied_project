#!/usr/bin/env python3
"""Read-only, non-destructive four-contract freeze evidence audit v0.2.

Run independently from the actual VideoAvatar repo root on Mac and SOL.
Does not create/modify files, endorse contracts, or assert independent execution
from copied report names alone. Understands original Wisdom and Epistemic freeze/report schemas.
Returns non-zero only for detected integrity errors.
"""
import argparse
import hashlib
import json
import re
import stat
import sys
from pathlib import Path

BASE = Path('data/corpus_structure/semantic_support/contracts/v0_3')
CAND = Path('data/corpus_structure/themes/candidates')
EXPECTED = {
    'policy': ('policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json', 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'),
    'rhetoric': ('themes/rhetoric_vs_other_arts_in_function_and_scope/p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json', '16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674'),
    'wisdom': ('themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json', '8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8'),
    'epistemic': ('themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json', '3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286'),
    'justice_piety': ('themes/the_relationship_between_justice_and_piety/p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.json', '4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473'),
}
SOURCE_PINS = {
    'v04': ('p1a_theme_candidates_v0.4_smoke.jsonl', '45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1'),
    'v05': ('p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl', 'c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a'),
}
FREEZES = {
 'rhetoric': {
   'theme':'rhetoric_vs_other_arts_in_function_and_scope',
   'signoff':'rhetoric_theme_contract_freeze_signoff_v0_3.md',
   'attestation': None,
   'checks': None,
 },
 'wisdom': {
   'theme':'the_nature_of_human_wisdom',
   'signoff':'wisdom_theme_contract_freeze_signoff_v0_3.md',
   'attestation':'wisdom_freeze_attestation_v0_3.json',
   'report':'human_wisdom_v0_3',
   'checks':46,
 },
 'epistemic': {
   'theme':'epistemic_basis_of_advice',
   'signoff':'epistemic_basis_of_advice_theme_contract_freeze_signoff_v0_3.md',
   'attestation':'epistemic_basis_of_advice_freeze_attestation_v0_3.json',
   'report':'epistemic_basis_of_advice_v0_3',
   'checks':71,
 },
 'justice_piety': {
   'theme':'the_relationship_between_justice_and_piety',
   'signoff':'the_relationship_between_justice_and_piety_theme_contract_freeze_signoff_v0_3.md',
   'attestation':'justice_piety_freeze_attestation_v0_3.json',
   'report':'the_relationship_between_justice_and_piety_v0_3',
   'checks':83,
 }
}

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):
            h.update(chunk)
    return h.hexdigest()

def check_pin(path, expected):
    if not path.is_file(): return 'MISSING'
    return 'MATCH' if digest(path)==expected else 'HASH_MISMATCH'

def md_decision(path):
    if not path.is_file():return 'MISSING'
    s=path.read_text(encoding='utf-8')
    match=re.search(r'^\*\*(?:Theme-contract decision|Freeze decision):\*\*\s*`([^`]+)`',s,re.M)
    if not match: return 'NO_EXPLICIT_DECISION'
    return match.group(1)

def readonly(path):
    return path.is_file() and (stat.S_IMODE(path.stat().st_mode)&0o222)==0

def load_json(path):
    if not path.is_file(): return None
    try: return json.loads(path.read_text(encoding='utf-8'))
    except (ValueError,OSError): return {'_parse_error':True}

def report_test(repo,kind,info):
    """Compare each version's actual report schema, not later-added fields.

    Wisdom v0.3 uses six required comparison fields and an array of check
    records; later Epistemic and Justice validators add validator_sha256
    and check_names. Missing required fields is a real failure; fields
    genuinely absent by design in the Wisdom schema are not.
    """
    rd=repo/BASE/'validation'/info['report']
    files=[rd/'results_local.json',rd/'results_sol.json']
    pair=[load_json(p) for p in files]
    if not all(isinstance(x,dict) and not x.get('_parse_error') for x in pair):
        return {'status':'MISSING_OR_INVALID_REPORT','report_files':[str(p) for p in files]}
    x,y=pair
    fields=['validation_status','sha256','check_counts','test_counts','failed_checks','contract_definition']
    if kind != 'wisdom':
        fields += ['validator_sha256','check_names']
    matches={field:(field in x and field in y and x[field]==y[field]) for field in fields}
    cc={'passed':info['checks'],'failed':0,'total':info['checks']}
    expected_ok=(x.get('check_counts')==cc and y.get('check_counts')==cc)
    checks_match=True
    if kind == 'wisdom':
        # This older validator writes `checks`, not `check_names`.
        def check_signature(record):
            rows=record.get('checks')
            if not isinstance(rows,list) or len(rows)!=info['checks']:
                return None
            if not all(isinstance(r,dict) and isinstance(r.get('name'),str)
                       and r.get('status')=='PASS' for r in rows):
                return None
            return [(r['name'],r['status']) for r in rows]
        a,b=check_signature(x),check_signature(y)
        checks_match=(a is not None and b is not None and a==b)
        matches['legacy_check_record_identities']=checks_match
    else:
        # Do not accept matching check-name lists that omit checks.
        checks_match=(isinstance(x.get('check_names'),list) and
                      len(x['check_names'])==info['checks'] and
                      len(y['check_names'])==info['checks'] and
                      len(set(x['check_names']))==info['checks'])
        matches['complete_check_name_list']=checks_match
    status_ok=(all(matches.values()) and expected_ok and
               x.get('validation_status')==y.get('validation_status')=='PASS' and
               x.get('failed_checks')==y.get('failed_checks')==[])
    return {
       'status':'PASS' if status_ok else 'REPORT_MISMATCH_OR_FAILURE',
       'schema':'legacy_wisdom' if kind=='wisdom' else 'current_v0_3',
       'check_counts_expected':cc,
       'matching_fields':matches,
       'local_sha256':digest(files[0]), 'sol_sha256':digest(files[1]),
    }


def attestation_pins(name,payload):
    """Attestation field names are defined by each historic finalizer."""
    if name=='epistemic':
        return (payload.get('frozen_contract_sha256')==EXPECTED[name][1] and
                payload.get('global_policy_sha256')==EXPECTED['policy'][1])
    # Wisdom and Justice use contract_sha256 and policy_sha256.
    return (payload.get('contract_sha256')==EXPECTED[name][1] and
            payload.get('policy_sha256')==EXPECTED['policy'][1])


def attestation_report_snapshots(name,payload,evidence):
    """Check freeze-time report snapshots against attestations, if present.

    Working validation reports may be rerun later; do not confuse their
    changed bytes with alteration of independently frozen snapshots.
    """
    if name=='wisdom':
        expected=payload.get('step3_reports_sha256')
    elif name=='epistemic':
        expected=payload.get('step3_report_sha256')
    else:
        expected={'results_local.json':payload.get('local_step3_report_sha256'),
                  'results_sol.json':payload.get('sol_step3_report_sha256')}
    if not isinstance(expected,dict):
        return 'MISSING_ATTESTED_REPORT_HASHES'
    for fn in ('results_local.json','results_sol.json'):
        path=evidence/fn
        if not isinstance(expected.get(fn),str):
            return 'MISSING_ATTESTED_REPORT_HASHES'
        if not path.is_file():
            return 'MISSING_FROZEN_REPORT_SNAPSHOT'
        if digest(path)!=expected[fn]:
            return 'FROZEN_REPORT_HASH_MISMATCH'
    return 'PINS_MATCH'

def run(repo):
    errors=[]
    results={'repository':str(repo),'source_files':{},'pinned_artifacts':{},'freeze_checks':{},'caveat':'File presence and reports are not independent evidence that two different physical machines executed a job. Run this tool separately on each host.'}
    for key,(f,pin) in SOURCE_PINS.items():
        result=check_pin(repo/CAND/f,pin)
        results['source_files'][key]=result
        if result=='HASH_MISMATCH':errors.append(f'{key} original candidate file altered')
    for key,(f,pin) in EXPECTED.items():
        path=repo/BASE/f
        result=check_pin(path,pin)
        results['pinned_artifacts'][key]={'integrity':result,'read_only':readonly(path) if path.is_file() else None}
        if result=='HASH_MISMATCH':errors.append(f'{key} SHA-256 differs from pinned source')
    for name,info in FREEZES.items():
        theme=repo/BASE/'themes'/info['theme']
        contract=repo/BASE/EXPECTED[name][0]
        signoff=theme/info['signoff']
        approval=md_decision(signoff)
        item={'owner_decision':approval,'signoff_read_only':readonly(signoff) if signoff.is_file() else None,'contract_read_only':readonly(contract) if contract.is_file() else None}
        if info['attestation']:
            a=theme/'freeze_evidence_v0_3'/info['attestation']
            payload=load_json(a)
            if payload is None: item['freeze_attestation']='MISSING'
            elif payload.get('_parse_error'):item['freeze_attestation']='INVALID_JSON';errors.append(name+' attestation invalid JSON')
            else:
                if not attestation_pins(name,payload):
                    item['freeze_attestation']='HASH_MISMATCH'
                    errors.append(name+' attestation has wrong pinned contract/policy hash')
                elif 'signoff_sha256' in payload and signoff.is_file() and payload['signoff_sha256']!=digest(signoff):
                    item['freeze_attestation']='SIGNOFF_HASH_MISMATCH'
                    errors.append(name+' signoff changed since freeze')
                else:
                    item['freeze_attestation']='PINS_MATCH'
                snapshots=attestation_report_snapshots(name,payload,a.parent)
                item['frozen_report_snapshots']=snapshots
                if snapshots in ('FROZEN_REPORT_HASH_MISMATCH','MISSING_ATTESTED_REPORT_HASHES'):
                    errors.append(name+' frozen report snapshot integrity failed')
                item['attestation_read_only']=readonly(a)
            item['mac_sol_report_comparison']=report_test(repo,name,info)
            if item['mac_sol_report_comparison']['status']=='REPORT_MISMATCH_OR_FAILURE': errors.append(name+' reports disagree or fail checks')
        else:
            item['freeze_attestation']='LEGACY_FORMAT_NOT_REQUIRED'
            item['mac_sol_report_comparison']={'status':'SEPARATE_RHETORIC_VALIDATION_LEGACY'}
        results['freeze_checks'][name]=item
    results['integrity_errors']=errors
    results['overall']='INTEGRITY_FAILURE' if errors else 'AUDIT_RECORDED__REVIEW_MISSING_EVIDENCE_BEFORE_CERTIFYING_FREEZE'
    return results

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root',default='.',help='VideoAvatar repository root')
    ap.add_argument('--json',action='store_true',help='print machine-readable report on stdout')
    args=ap.parse_args()
    repo=Path(args.repo_root).resolve()
    if not (repo/BASE/'policy').is_dir():
        print('ERROR: Not a VideoAvatar project root with installed v0.3 policy; no files modified.',file=sys.stderr)
        return 2
    r=run(repo)
    if args.json:
        print(json.dumps(r,indent=2,ensure_ascii=False))
    else:
        print('READ-ONLY FOUR-CONTRACT FREEZE AUDIT')
        print('Root:',repo)
        for key,value in r['source_files'].items():print('SOURCE',key,value)
        for key,v in r['pinned_artifacts'].items():print('PIN',key,v['integrity'],'read-only:',v['read_only'])
        for key,v in r['freeze_checks'].items():
            print('FREEZE',key,'owner:',v['owner_decision'],'attestation:',v['freeze_attestation'],'reports:',v['mac_sol_report_comparison']['status'],'frozen_snapshots:',v.get('frozen_report_snapshots','N/A'))
        print('INTEGRITY ERRORS:',len(r['integrity_errors']))
        for e in r['integrity_errors']:print(' -',e)
        print('SUMMARY:',r['overall'])
        print('Reminder: run separately on Mac and SOL. Never infer a freeze from VERIFICATION-only output.')
    return 1 if r['integrity_errors'] else 0

if __name__=='__main__':
    raise SystemExit(main())
