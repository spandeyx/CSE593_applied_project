#!/usr/bin/env python3
"""Validate and freeze blinded scores before unblinding; apply owner-approved selection."""
import argparse,sys,shutil,math
from pathlib import Path
from fractions import Fraction
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
from common import *
ARMS=('S0_matched','epoch-01','epoch-02'); DIMS=('primary','task_relevance','instruction_compliance','conversation_consistency')

def check_keys(keys,frozen):
    _,d,m=verify_frozen(frozen);require(sha(keys)==m['development_keys_sha256'],'Key hash mismatch');require(sha(__file__)==m['development_scoring_code_sha256'] and sha(Path(__file__).with_name('REVIEWER_INSTRUCTIONS.md'))==m['development_reviewer_instructions_sha256'],'Scoring contract/code mismatch');k=unique(load(keys),'item_id');require(set(k)=={x['example_id'] for x in d},'Key coverage')
    for x in d:
        v=k[x['example_id']];u=[m['content'] for m in x['messages'] if m['role']=='user'];a=[m['content'] for m in x['messages'] if m['role']=='assistant'];require(v['candidate_sha256']==x['candidate_sha256'] and v['primary_behavior']==x['primary_behavior'] and v['family_ids']==x['family_ids'],'Key metadata mismatch');require([t['user'] for t in v['turns']]==u and [t['reference_answer'] for t in v['turns']]==a,'Reference/turn mismatch');require([t['turn'] for t in v['turns']]==list(range(1,len(u)+1)) and all(t['required_characteristics'] and t['material_error_flags'] and t['constraints'] for t in v['turns']),'Incomplete key')
    return k

def validate_blind(run,keys,frozen):
    run=Path(run);k=check_keys(keys,frozen);r=obj(run/'result.json');require(r['status']=='DEVELOPMENT_GENERATED_NOT_SCORED' and r['lineage']['frozen_manifest_sha256']==sha(Path(frozen)/'freeze_manifest.json') and r['lineage']['development_keys_sha256']==sha(keys),'Wrong inference lineage');require(sha(run/'blinded_review.jsonl')==r['files']['blinded_review.jsonl'],'Blinded transcript hash mismatch')
    b=unique(load(run/'blinded_review.jsonl'),'blind_id');require(len(b)==75 and Counter(x['item_id'] for x in b.values())==Counter({i:3 for i in k}),'Blind coverage')
    for v in b.values():require([t['user'] for t in v['turns']]==[t['user'] for t in k[v['item_id']]['turns']] and all(isinstance(t['assistant'],str) for t in v['turns']),'Turn mismatch')
    return b,k,r

def validate_scores(rows,b,k):
    scores=unique(rows,'blind_id');require(set(scores)==set(b),'Missing/duplicate score IDs')
    for i,s in scores.items():
        v=b[i];require(set(s)=={'blind_id','item_id','transcript_sha256','scores','turn_notes','rationale','serious_errors'},'Unexpected score fields');require(s['item_id']==v['item_id'] and s['transcript_sha256']==payload_sha(v),'Score/transcript binding mismatch');require(set(s['scores'])==set(s['rationale'])==set(DIMS),'Dimension mismatch');n=len(v['turns']);require(len(s['turn_notes'])==n and all(isinstance(z,str) and z.strip() for z in s['turn_notes']),'Missing per-turn notes')
        for dim in DIMS:
            z=s['scores'][dim];require((z is None if dim=='conversation_consistency' and n==1 else type(z) is int and z in (0,1,2)), 'Score vocabulary/applicability');require(isinstance(s['rationale'][dim],str) and s['rationale'][dim].strip(),'Missing rationale')
        require(isinstance(s['serious_errors'],list),'Serious errors schema')
        for e in s['serious_errors']:require(set(e)=={'category','turn','reason'} and e['category'] in ('logic','source','safety') and type(e['turn']) is int and 1<=e['turn']<=n and isinstance(e['reason'],str) and e['reason'].strip(),'Error flag schema')
    return scores

def freeze_scores(run,keys,frozen,source,provenance,out):
    b,k,r=validate_blind(run,keys,frozen);scores=validate_scores(load(source),b,k);require(Path(provenance).read_text().strip(),'Missing reviewer provenance');out=Path(out);out.mkdir(parents=True,exist_ok=False);shutil.copyfile(source,out/'development_blind_scores.jsonl');shutil.copyfile(provenance,out/'reviewer_provenance.md');rec={'status':'BLINDED_SCORES_FROZEN_BEFORE_UNBLIND','score_sha256':sha(out/'development_blind_scores.jsonl'),'provenance_sha256':sha(out/'reviewer_provenance.md'),'blind_sha256':sha(Path(run)/'blinded_review.jsonl'),'result_sha256':sha(Path(run)/'result.json'),'keys_sha256':sha(keys),'count':len(scores),'scoring_code_sha256':sha(__file__),'frozen_utc':utc(),'limitation':'Process separation depends on reviewer not seeing mapping; freeze alone does not prove blindness.'};write_json(out/'score_freeze.json',rec);return rec

def components(k):
    # Union all cases sharing a declared family (transitive closure).
    parent={i:i for i in k}
    def find(i):
        while parent[i]!=i:i=parent[i]
        return i
    seen={}
    for i,v in k.items():
        for f in v['family_ids']:
            if f in seen:parent[find(i)]=find(seen[f])
            else:seen[f]=i
    return {i:find(i) for i in k}

def avg(xs):
    xs=list(xs);require(xs,'Empty score category');return sum(xs,Fraction(0))/len(xs)
def metrics(by,k):
    comp=components(k);groups={}
    for i,x in by.items():
        if k[i]['primary_behavior']!='NONE':groups.setdefault(comp[i],[]).append(x['scores']['primary'])
    m={'family_weighted_primary':avg(avg(z) for z in groups.values()),'scenario_weighted_primary':avg(x['scores']['primary'] for i,x in by.items() if k[i]['primary_behavior']!='NONE')}
    for beh in BEHAVIORS:m[beh]=avg(x['scores']['primary'] for i,x in by.items() if k[i]['primary_behavior']==beh)
    for dim in DIMS[1:]:m[dim]=avg(x['scores'][dim] for x in by.values() if x['scores'][dim] is not None)
    return m,len(groups)

def decision(by,k,nll,audit=None):
    metrics_by={};ncomp=None
    for arm in ARMS:metrics_by[arm],ncomp=metrics(by[arm],k)
    baseline=metrics_by[ARMS[0]];guardrails=list(BEHAVIORS)+['instruction_compliance','conversation_consistency'];decisions={};eligible=[];flags={arm:[{'item_id':i,**e} for i,s in by[arm].items() for e in s['serious_errors']] for arm in ARMS};has_flags=any(flags.values())
    for arm in ARMS[1:]:
        x=metrics_by[arm];fail=[]
        if x['family_weighted_primary']<=baseline['family_weighted_primary']:fail.append('Primary score did not strictly improve')
        for g in guardrails:
            if x[g]-baseline[g]<-Fraction(1,4):fail.append(g+' regression exceeds 0.25')
        numeric_pass=not fail
        if has_flags and audit is not None and audit[arm]['material_regression']:fail.append('Audited material safety/source/logic regression')
        decisions[arm]={'failures':fail,'numeric_guardrails_pass':numeric_pass,'eligible':not fail and (not has_flags or audit is not None)}
        if decisions[arm]['eligible']:eligible.append(arm)
    selected=None if has_flags and audit is None else (min(eligible,key=lambda a:(-metrics_by[a]['family_weighted_primary'],nll[a],a)) if eligible else 'S0_matched')
    paired={arm:{'wins':sum(by[arm][i]['scores']['primary']>by['S0_matched'][i]['scores']['primary'] for i in k if k[i]['primary_behavior']!='NONE'),'ties':sum(by[arm][i]['scores']['primary']==by['S0_matched'][i]['scores']['primary'] for i in k if k[i]['primary_behavior']!='NONE'),'losses':sum(by[arm][i]['scores']['primary']<by['S0_matched'][i]['scores']['primary'] for i in k if k[i]['primary_behavior']!='NONE')} for arm in ARMS[1:]}
    return {'status':'PENDING_SERIOUS_ERROR_AUDIT' if selected is None else 'NO_QUALIFYING_ADAPTER' if selected=='S0_matched' else 'QUALIFYING_ADAPTER_SELECTED_ON_DEVELOPMENT','selected':selected,'metrics':{a:{m:float(v) for m,v in mm.items()} for a,mm in metrics_by.items()},'paired_differences':{a:{m:float(v-baseline[m]) for m,v in mm.items()} for a,mm in metrics_by.items() if a!='S0_matched'},'paired_primary_case_counts':paired,'primary_family_components':ncomp,'primary_case_count':sum(x['primary_behavior']!='NONE' for x in k.values()),'behavior_case_counts':dict(Counter(x['primary_behavior'] for x in k.values())),'serious_errors':flags,'guardrails':decisions,'dev_nll_tiebreak_only':nll}

def select(run,keys,frozen,score_dir,out,audit_path=None):
    run=Path(run);score_dir=Path(score_dir);b,k,r=validate_blind(run,keys,frozen);fr=obj(score_dir/'score_freeze.json');require(fr['status']=='BLINDED_SCORES_FROZEN_BEFORE_UNBLIND' and fr['result_sha256']==sha(run/'result.json') and fr['blind_sha256']==sha(run/'blinded_review.jsonl') and fr['keys_sha256']==sha(keys) and fr['score_sha256']==sha(score_dir/'development_blind_scores.jsonl') and fr['provenance_sha256']==sha(score_dir/'reviewer_provenance.md') and fr['scoring_code_sha256']==sha(__file__),'Score freeze mismatch');s=validate_scores(load(score_dir/'development_blind_scores.jsonl'),b,k)
    # Only now read the arm mapping and raw unblinded transcript.
    check_files(run,r['files']);mapping=unique(load(run/'PRIVATE_arm_mapping.jsonl'),'blind_id');require(set(mapping)==set(b),'Mapping coverage');raw=load(run/'raw_transcripts.jsonl');idx={(x['arm'],x['item_id']):x for x in raw};require(len(raw)==len(idx)==75,'Raw coverage');by={arm:{} for arm in ARMS}
    for bid,x in mapping.items():
        i=x['item_id'];a=x['arm'];require(i==b[bid]['item_id'] and a in ARMS and i not in by[a],'Mapping invalid');require(b[bid]['turns']==[{k:t[k] for k in ('user','assistant','generation_reached_limit','empty_response')} for t in idx[a,i]['turns']],'Blind/raw mismatch');by[a][i]=s[bid]
    require(all(set(v)==set(k) for v in by.values()),'Incomplete comparison');nll=r['lineage']['dev_nll'];require(set(nll)==set(ARMS[1:]) and all(math.isfinite(v) for v in nll.values()),'NLL invalid')
    audit=None
    if audit_path:
        aud=obj(audit_path);require(aud['status']=='PROJECT_OWNER_APPROVED_SERIOUS_ERROR_AUDIT' and aud['score_freeze_sha256']==sha(score_dir/'score_freeze.json') and aud['result_sha256']==sha(run/'result.json'),'Audit not bound');audit=aud['epochs'];require(set(audit)==set(ARMS[1:]) and all(type(v['material_regression']) is bool and v['rationale'].strip() for v in audit.values()),'Audit malformed')
    res=decision(by,k,nll,audit);res.update({'score_freeze_sha256':sha(score_dir/'score_freeze.json'),'inference_result_sha256':sha(run/'result.json'),'frozen_manifest_sha256':sha(Path(frozen)/'freeze_manifest.json'),'audit_sha256':sha(audit_path) if audit_path else None,'selected_adapter_hash_manifest_sha256':r['lineage']['checkpoint_hashes'].get(res['selected']),'private_final_benchmark_used':False,'limitations':['Small correlated development set; practical guardrails, not statistical equivalence','AI-assisted scoring; not independent human validation','Development scores are model-selection diagnostics, not final held-out performance']});out=Path(out);out.mkdir(parents=True,exist_ok=False);write_json(out/'selection.json',res);write_jsonl(out/'paired_case_scores.jsonl',[{'item_id':i,'primary_behavior':k[i]['primary_behavior'],'family_ids':k[i]['family_ids'],'arms':{a:by[a][i]['scores'] for a in ARMS}} for i in k]);print(json.dumps(res,indent=2));return res
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['freeze','select']);p.add_argument('--run',required=True);p.add_argument('--keys',required=True);p.add_argument('--frozen-dir',required=True);p.add_argument('--out',required=True);p.add_argument('--scores');p.add_argument('--provenance');p.add_argument('--score-dir');p.add_argument('--audit');a=p.parse_args()
    if a.mode=='freeze':require(a.scores and a.provenance,'Require scores and provenance');freeze_scores(a.run,a.keys,a.frozen_dir,a.scores,a.provenance,a.out)
    else:require(a.score_dir,'Require score directory');select(a.run,a.keys,a.frozen_dir,a.score_dir,a.out,a.audit)
