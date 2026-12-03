#!/usr/bin/env python3
"""Coordinator-only release. No private benchmark text or evaluator mapping is read."""
import argparse,shutil,zipfile
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'runtime'))
from ability_common import *

def normalized(s):return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',s).casefold()))
def validate_inputs(original,candidates,semantic,provenance,private,sweep_final):
    original=original_runtime(Path(original)/'runtime');from common import verify_frozen
    train,dev,_=verify_frozen(original/'frozen')
    require(sha(candidates)==spec()['candidate_sha256'],'Candidate batch differs from frozen exact revision');allrows=load(candidates);ids=unique(allrows,'candidate_id');require(len(ids)==50,'Candidate coverage')
    existing_families={f for x in train+dev for f in x['family_ids']};existing_users={normalized(m['content']) for x in train+dev for m in x['messages'] if m['role']=='user'};seen=set();families=set()
    for x in allrows:
        candidate_check(x);f=x['family_ids'][0];require(f not in existing_families and f not in families,'Existing or repeated family');families.add(f)
        u=tuple(normalized(s) for s in x['user_turns']);require(u not in seen and not any(z in existing_users for z in u),'Exact prior user-turn or duplicate conversation detected');seen.add(u)
    ss=unique(load(semantic),'candidate_id');pp=unique(load(private),'candidate_id');require(set(ss)==set(pp)==set(ids),'Review/screen exact ID coverage')
    require(Path(provenance).read_text().strip(),'Missing independent review provenance')
    for i,x in ids.items():
        s,p=ss[i],pp[i];require(set(s)=={'candidate_id','candidate_sha256','status','rationale'} and s['candidate_sha256']==payload_sha(x) and s['status'] in ('PASS','HOLD','BLOCK') and isinstance(s['rationale'],str) and s['rationale'].strip(),'Semantic disposition invalid: '+i)
        require(set(p)=={'candidate_id','status'} and p['status'] in ('PASS','HOLD','BLOCK'),'Private disposition invalid: '+i)
    # Exact previously frozen sweep and owner audit. No fabricated approval, no benchmark access.
    sf=Path(sweep_final);sel=obj(sf/'selection.json');aud=sf/'owner_approved_audit.json';sp=spec()
    require(sel['status']=='NO_QUALIFYING_ADAPTER' and sel['selected']=='BF16_000' and sel['stage']=='sweep' and sel['spec_sha256']==sp['original_recovery_spec_sha256'] and sel['inference_result_sha256']==sp['sweep_result_sha256'] and sel['score_freeze_sha256']==sp['sweep_freeze_sha256'] and sel['audit_sha256']==sp['sweep_audit_sha256']==sha(aud) and sel['audit_approval']=='Explicit owner terminal confirmation' and sel['private_final_benchmark_used'] is False,'Finalize the original sweep audit first; exact approved result required')
    require(all(not d['numeric_guardrails_pass'] for d in sel['guardrails'].values()),'Unexpected qualifying sweep result')
    selected=[x for x in allrows if ss[x['candidate_id']]['status']==pp[x['candidate_id']]['status']=='PASS'];counts=counts_ok(selected)
    ledger=[{'candidate_id':i,'candidate_sha256':payload_sha(x),'semantic_status':ss[i]['status'],'private_status':pp[i]['status']} for i,x in ids.items()]
    manifest={'status':'OWNER_APPROVED_ABILITY_RELEASE','spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes(),'candidate_file_sha256':sha(candidates),'semantic_review_sha256':sha(semantic),'reviewer_provenance_sha256':sha(provenance),'private_dispositions_sha256':sha(private),'sweep_result_sha256':sp['sweep_result_sha256'],'sweep_audit_sha256':sha(aud),'sweep_selection_sha256':sha(sf/'selection.json'),'category_counts':counts,'selected_count':len(selected),'semantic_counts':dict(Counter(x['status'] for x in ss.values())),'private_counts':dict(Counter(x['status'] for x in pp.values())),'private_screen_binding':'Owner attests these exact candidate bytes were submitted under the previously frozen private procedure; disposition-only response cannot cryptographically attest semantic screening.','private_final_benchmark_used':False,'training':sp['training']}
    return selected,ledger,manifest

def release(original,candidates,semantic,provenance,private,sweep_final,out):
    selected,ledger,m=validate_inputs(original,candidates,semantic,provenance,private,sweep_final);out=Path(out);require(not out.exists(),'Release directory exists; use fresh path')
    print(json.dumps(m,indent=2));print('Exact selected payload manifest SHA-256:',payload_sha([{'candidate_id':x['candidate_id'],'candidate_sha256':payload_sha(x)} for x in selected]));print('Verify that the returned private dispositions concern this exact candidate batch. Review the plan and coverage before authorizing.')
    require(input('Type APPROVE ABILITY RELEASE to authorize only this bounded continuation: ')=='APPROVE ABILITY RELEASE','Owner approval missing')
    out.mkdir(parents=True,exist_ok=False);write_jsonl(out/'selected_candidates.jsonl',selected);write_jsonl(out/'decision_ledger.jsonl',ledger);m['files']={n:sha(out/n) for n in ('selected_candidates.jsonl','decision_ledger.jsonl')};m['approved_utc']=utc();m['approval_method']='Explicit owner terminal confirmation';write_json(out/'manifest.json',m);verify_release(out)
    print('OWNER_APPROVED_ABILITY_RELEASE',len(selected),'manifest SHA-256',sha(out/'manifest.json'))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--original',required=True);p.add_argument('--candidates',default=str(ROOT/'review/candidates.jsonl'));p.add_argument('--semantic',required=True);p.add_argument('--provenance',required=True);p.add_argument('--private',required=True);p.add_argument('--sweep-final',required=True);p.add_argument('--out',required=True);a=p.parse_args();release(a.original,a.candidates,a.semantic,a.provenance,a.private,a.sweep_final,a.out)
