#!/usr/bin/env python3
"""P1A eight v0.3 contract guarded freeze. Never writes before explicit owner approval.

Commands:
  precheck: validate exact pins, readiness evidence and approval state (read-only)
  freeze: copy exact JSON bytes to new frozen theme directories, write attestations

This reuses existing audit evidence; it DOES NOT rerun prior 243 tests.
"""
from __future__ import annotations
import argparse, hashlib, importlib.util, json, re, sys
from pathlib import Path

ROOT=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
STAGE=ROOT/'strict_contracts/eight_v0_3_corrected_v0_2'
FROZEN=Path('data/corpus_structure/semantic_support/contracts/v0_3/themes')
HERE=ROOT/'freeze_authorization/eight_v0_3_v0_1'
AUDIT_SCRIPT=ROOT/'pre_freeze_technical_audit/eight_v0_3_v0_2/audit_eight_freeze_readiness_v0_2.py'
READINESS=ROOT/'pre_freeze_technical_audit/eight_v0_3_v0_2/reports/freeze_readiness_mac_01.json'
SIGNOFF=HERE/'eight_contract_freeze_owner_signoff_v0_1.md'
OUTPUT=HERE/'freeze_evidence_v0_3'
OWNER='Sarthak Pandey'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):h.update(chunk)
    return h.hexdigest()

def packed(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,indent=2)+'\n').encode('utf-8')

def req(value,msg):
    if not value:raise RuntimeError(msg)

def field(s,name):
    m=re.search(r'^\*\*'+re.escape(name)+r':\*\*\s*`([^`]+)`\s*$',s,re.M)
    req(m is not None,'Missing or ambiguous signoff field: '+name)
    return m.group(1)

def check(repo):
    path=repo/READINESS
    req(path.is_file(),'Missing signed-ready audit output: '+str(path))
    saved=json.loads(path.read_text(encoding='utf-8'))
    req(saved['decision']=='READY_TO_FREEZE' and saved['blockers']==[],'Previous readiness report is blocked')
    req(len(saved['checks'])==7 and all(x['status']=='PASS' for x in saved['checks']), 'Expected seven passing audit gates')
    req(not saved['freeze_performed'], 'Unexpected previously frozen readiness source')
    # Re-check pins and evidence using existing read-only audit code; no tests rerun.
    spec=importlib.util.spec_from_file_location('p1a_readiness',repo/AUDIT_SCRIPT)
    req(spec is not None and spec.loader is not None,'Missing readiness audit implementation')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    current=module.run(repo)
    req(current['decision']=='READY_TO_FREEZE', 'Current repo is BLOCKED: '+str(current['blockers']))
    for k,v in saved['evidence'].items():
        req(current['evidence'].get(k)==v,'Evidence drift since READY_TO_FREEZE: '+k)
    manifest=json.loads((repo/STAGE/'candidate_manifest_v0_2.json').read_text(encoding='utf-8'))
    entries=manifest['entries']
    req(len(entries)==8,'Expected eight candidates')
    actual={e['slug']:e['sha256'] for e in entries}
    req(actual==saved['evidence']['eight_exact_candidate_hashes'],'Candidate SHA map mismatches readiness')
    sheet=(repo/SIGNOFF).read_text(encoding='utf-8')
    req(len(re.findall(r'^- \[x\] I ',sheet,re.M))==4,'All four owner acknowledgments must be checked')
    req(field(sheet,'Freeze decision')=='APPROVE_AND_FREEZE','Owner final decision is not APPROVE_AND_FREEZE')
    req(field(sheet,'Contract owner')==OWNER,'Contract owner differs')
    req(field(sheet,'Owner confirmation (type your full name)')==OWNER,'Owner confirmation must exactly match owner')
    date=field(sheet,'Freeze signoff date (YYYY-MM-DD)')
    req(re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])-([0-2]\d|3[01])',date)!=None,'Owner signoff date missing/invalid')
    from datetime import date as d
    try:d.fromisoformat(date)
    except ValueError:raise RuntimeError('Invalid Gregorian signoff date')
    for slug,h in actual.items():
        req(f'| `{slug}` | `{h}` |' in sheet, 'Signoff table hash differs: '+slug)
    req(len(re.findall(r'^\| `[^`]+` \| `[a-f0-9]{64}` \|$',sheet,re.M))==8,'Signoff table must contain exactly eight hash rows')
    req(f'Policy SHA-256: `{saved["evidence"]["pinned_policy_sha256"]}`' in sheet,'Policy pin differs in signoff')
    return saved,entries,date

def freeze(repo,saved,entries,date):
    h_sheet=sha(repo/SIGNOFF); h_report=sha(repo/READINESS)
    statements=[]; outputs=[]
    for e in entries:
        slug=e['slug']; source=repo/STAGE/e['filename']; expected=e['sha256']
        req(source.is_file() and sha(source)==expected,'Unexpected candidate bytes: '+slug)
        destination=repo/FROZEN/slug/('p1a_v0_5_3_theme_facet_contract_'+slug+'_v0_3.json')
        attfile=repo/OUTPUT/'attestations'/('freeze_attestation_'+slug+'_v0_3.json')
        att={
            'attestation_version':'v0.1', 'decision':'FROZEN', 'theme_id':slug,
            'contract_version':'v0.3', 'frozen_file':str(destination.relative_to(repo)),
            'contract_sha256':expected, 'policy_sha256':saved['evidence']['pinned_policy_sha256'],
            'consolidated_owner_signoff_sha256':h_sheet,
            'owner_confirmation':OWNER, 'owner_signoff_date':date,
            'freeze_readiness_report_sha256':h_report,
            'held_out_semantic_accuracy_certified':False,
            'note':'Exact-byte technical contract freeze; does not establish held-out semantic accuracy.'
        }
        statements.append(att);outputs.extend([(destination,source.read_bytes()),(attfile,packed(att))])
    record={'manifest_version':'v0.1','decision':'FROZEN', 'owner_confirmation':OWNER,
            'owner_signoff_date':date, 'owner_signoff_sha256':h_sheet,
            'readiness_report_sha256':h_report,'policy_sha256':saved['evidence']['pinned_policy_sha256'],
            'contracts':[{k:a[k] for k in ('theme_id','frozen_file','contract_sha256')}
                         for a in statements],
            'attestation_sha256':{a['theme_id']:hashlib.sha256(packed(a)).hexdigest() for a in statements},
            'limitations':['Development-set-informed only','Passage-level semantic accuracy unmeasured']}
    outputs.append((repo/OUTPUT/'eight_contract_freeze_manifest_v0_3.json',packed(record)))
    # Strict no-overwrite rule avoids modifying any existing frozen contract or record.
    existing=[str(p) for p,_ in outputs if p.exists()]
    req(not existing,'Freeze destination(s) already exist; refusing to overwrite: '+repr(existing))
    for p,blob in outputs:
        p.parent.mkdir(parents=True,exist_ok=True)
        with p.open('xb') as f:f.write(blob)
        p.chmod(0o444)
    for p,blob in outputs:req(p.read_bytes()==blob,'Post-write verification failed: '+str(p))
    print('FROZEN: 8 exact byte-identical v0.3 contracts and 8 attestations')
    print('Manifest:',outputs[-1][0]);print('Owner signoff SHA-256:',h_sheet)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['precheck','freeze']);ap.add_argument('--repo-root',type=Path,default=Path('.'))
    args=ap.parse_args()
    try:
        repo=args.repo_root.resolve(); saved,entries,date=check(repo)
        print('OWNER SIGNOFF: PASS, exact 8-contract hashes and 7-gate readiness evidence match')
        if args.command=='freeze':freeze(repo,saved,entries,date)
        else:print('PRECHECK: PASS; no files modified')
    except Exception as e:
        print('BLOCKED:',type(e).__name__+': '+str(e),file=sys.stderr)
        return 2
    return 0

if __name__=='__main__':raise SystemExit(main())
