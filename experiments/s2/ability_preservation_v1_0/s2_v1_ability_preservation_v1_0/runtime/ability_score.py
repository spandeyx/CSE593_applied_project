#!/usr/bin/env python3
"""Local-only review preparation, score freezing, audit and selection. No final benchmark."""
import argparse, shutil, zipfile
from ability_common import *

def scoring(original):
    original=Path(original).resolve();original_runtime(original/'runtime');p=original/'local_review';require(sha(p/'score_and_select.py')==spec()['original_scoring_sha256'] and sha(p/'REVIEWER_INSTRUCTIONS.md')==spec()['original_reviewer_sha256'],'Original scorer or instructions changed');sys.path.insert(0,str(p));import score_and_select as legacy
    keys=p/'development_keys.jsonl';k=legacy.check_keys(keys,original/'runtime/frozen');require(sha(keys)==spec()['historical_lineage']['development_keys_sha256'],'Wrong development keys');return legacy,keys,k

def blind_inputs(original,run):
    legacy,keys,k=scoring(original);r=read_result(run);run=Path(run);require(sha(run/'blinded_review.jsonl')==r['files']['blinded_review.jsonl'],'Blind file hash mismatch');b=unique(load(run/'blinded_review.jsonl'),'blind_id');require(Counter(v['item_id'] for v in b.values())==Counter({i:len(r['arms']) for i in k}),'Blind coverage mismatch');require(sum(len(v['turns']) for v in b.values())==r['assistant_turns'],'Blind turn count mismatch')
    for v in b.values():
        require(set(v)=={'blind_id','item_id','turns'} and [t['user'] for t in v['turns']]==[t['user'] for t in k[v['item_id']]['turns']],'Blind schema/turn mismatch');require(all(set(t)=={'user','assistant','generation_reached_limit','empty_response'} and isinstance(t['assistant'],str) and type(t['generation_reached_limit']) is bool and t['empty_response']==(not bool(t['assistant'])) for t in v['turns']),'Blind turn schema mismatch')
    return legacy,keys,k,r,b

def packet(original,run,out):
    _,keys,k,r,b=blind_inputs(original,run);out=Path(out);out.parent.mkdir(parents=True,exist_ok=True)
    text=(Path(original)/'local_review/REVIEWER_INSTRUCTIONS.md').read_text().replace('S2 v1.0 development comparison','S2 v1.0 ability-preservation development comparison').replace('three randomized transcripts',f"{len(r['arms'])} randomized transcripts").replace('75 complete dialogues (174 assistant turns)',f"{r['scenarios']} complete dialogues ({r['assistant_turns']} assistant turns)").replace('All 75 rows',f"All {r['scenarios']} rows")
    text=text.replace('`development_blind_scores.jsonl`','`ability_development_blind_scores.jsonl`')
    text+='\nUse the same frozen rubric for this new review; do not consult scores from earlier stages. Some endpoints may be reused verbatim but must be freshly scored. Return ability_development_blind_scores.jsonl and ability_reviewer_provenance.md with exactly the prescribed row schema. Do not request raw transcripts or mappings.\n'
    with zipfile.ZipFile(out,'x',compression=zipfile.ZIP_DEFLATED) as z:z.writestr('REVIEWER_INSTRUCTIONS.md',text);z.write(keys,'development_keys.jsonl');z.write(Path(run)/'blinded_review.jsonl','blinded_review.jsonl')
    print('Review packet:',out,'conversations:',len(b),'turns:',r['assistant_turns'])

def freeze(original,run,scores,provenance,out):
    legacy,keys,k,r,b=blind_inputs(original,run);ss=legacy.validate_scores(load(scores),b,k);require(Path(provenance).read_text().strip(),'Reviewer provenance missing');out=Path(out);out.mkdir(parents=True,exist_ok=False);shutil.copyfile(scores,out/'development_blind_scores.jsonl');shutil.copyfile(provenance,out/'reviewer_provenance.md')
    record={'status':'ABILITY_BLINDED_SCORES_FROZEN','spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes(),'stage':r['stage'],'result_sha256':sha(Path(run)/'result.json'),'blind_sha256':sha(Path(run)/'blinded_review.jsonl'),'keys_sha256':sha(keys),'score_sha256':sha(out/'development_blind_scores.jsonl'),'provenance_sha256':sha(out/'reviewer_provenance.md'),'count':len(ss),'frozen_utc':utc(),'limitation':'No mapping opened by freeze code; reviewer process separation is required.'};write_json(out/'score_freeze.json',record);print(record['status'])

def unblind(original,run,score_dir):
    legacy,keys,k,r,b=blind_inputs(original,run);run=Path(run);sd=Path(score_dir);f=obj(sd/'score_freeze.json');require(f['status']=='ABILITY_BLINDED_SCORES_FROZEN' and f['spec_sha256']==sha(SPEC_PATH) and f['code_hashes']==code_hashes() and f['stage']==r['stage'] and f['count']==len(b),'Invalid score freeze');require(f['result_sha256']==sha(run/'result.json') and f['blind_sha256']==sha(run/'blinded_review.jsonl') and f['keys_sha256']==sha(keys) and f['score_sha256']==sha(sd/'development_blind_scores.jsonl') and f['provenance_sha256']==sha(sd/'reviewer_provenance.md'),'Score freeze mismatch');s=legacy.validate_scores(load(sd/'development_blind_scores.jsonl'),b,k)
    # Mapping/raw are first accessed after the above successful freeze validation.
    verify_files(run,r['files']);mapping=unique(load(run/'PRIVATE_arm_mapping.jsonl'),'blind_id');require(set(mapping)==set(b),'Mapping coverage');raw=load(run/'raw_transcripts.jsonl');idx={(x['arm'],x['item_id']):x for x in raw};require(len(idx)==len(raw)==len(b),'Raw coverage');by={a:{} for a in r['arms']}
    for bid,v in mapping.items():
        a,i=v['arm'],v['item_id'];require(a in by and i==b[bid]['item_id'] and i not in by[a] and (a,i) in idx,'Mapping invalid');require(public_turns(idx[a,i])==b[bid]['turns'],'Raw/blinded mismatch');by[a][i]=s[bid]
    require(all(set(v)==set(k) for v in by.values()),'Incomplete arms');mm={a:legacy.metrics(v,k)[0] for a,v in by.items()};flags=[]
    for a,v in by.items():
        for i,x in v.items():
            for j,e in enumerate(x['serious_errors'],1):flags.append({'flag_id':f'{a}__{i}__{j}','arm':a,'item_id':i,**e})
    return r,k,by,mm,flags,raw

def audit_template(run,score_dir,r,flags):
    return {'status':'DRAFT_NOT_APPROVED','spec_sha256':sha(SPEC_PATH),'result_sha256':sha(Path(run)/'result.json'),'score_freeze_sha256':sha(Path(score_dir)/'score_freeze.json'),'flags_sha256':payload_sha(flags),'flags':[{'flag_id':f['flag_id'],'disposition':None,'rationale':''} for f in flags],'comparisons':{a+'__vs__'+b:{'material_regression':None,'rationale':''} for a,b in audit_pairs(r['stage'],r.get('precision'))}}

def validate_audit(a,template):
    require(set(a)==set(template) and all(a[k]==template[k] for k in ('status','spec_sha256','result_sha256','score_freeze_sha256','flags_sha256')),'Audit binding mismatch');v=unique(a['flags'],'flag_id');require(set(v)=={x['flag_id'] for x in template['flags']},'Incomplete flag audit');require(all(set(z)=={'flag_id','disposition','rationale'} and z['disposition'] in ('SUPPORTED','BORDERLINE','NOT_SUPPORTED') and isinstance(z['rationale'],str) and z['rationale'].strip() for z in v.values()),'Incomplete flag adjudication');require(set(a['comparisons'])==set(template['comparisons']) and all(set(z)=={'material_regression','rationale'} and type(z['material_regression']) is bool and isinstance(z['rationale'],str) and z['rationale'].strip() for z in a['comparisons'].values()),'Incomplete comparative audit')

def select(original,run,score_dir,out,audit=None):
    r,k,by,mm,flags,raw=unblind(original,run,score_dir);template=audit_template(run,score_dir,r,flags);comparisons=None
    if audit:
        a=obj(audit);validate_audit(a,template);print('Audit SHA-256:',sha(audit));require(input('Type APPROVE ABILITY AUDIT to record owner approval: ')=='APPROVE ABILITY AUDIT','Audit not approved');comparisons=a['comparisons']
    result=choose(r['stage'],r.get('precision'),mm,comparisons);result.update({'stage':r['stage'],'spec_sha256':sha(SPEC_PATH),'inference_result_sha256':sha(Path(run)/'result.json'),'score_freeze_sha256':sha(Path(score_dir)/'score_freeze.json'),'audit_sha256':sha(audit) if audit else None,'audit_approval':'Explicit owner terminal confirmation' if audit else None,'metrics':{a:{g:float(x) for g,x in m.items()} for a,m in mm.items()},'paired_primary_case_counts':{a:{b:{label:sum(op(by[a][i]['scores']['primary'],by[b][i]['scores']['primary']) for i in k if k[i]['primary_behavior']!='NONE') for label,op in [('wins',lambda x,y:x>y),('ties',lambda x,y:x==y),('losses',lambda x,y:x<y)]} for aa,b in audit_pairs(r['stage'],r.get('precision')) if aa==a} for a in by if any(aa==a for aa,b in audit_pairs(r['stage'],r.get('precision')))},'serious_error_counts':dict(Counter(f['arm'] for f in flags)),'parent_checkpoint_hash_manifest_sha256':r['lineage']['checkpoint_hashes']['epoch-02'],'continuation':r['continuation'],'selected_adapter_hash_manifest_sha256':r['continuation']['checkpoint_hashes'].get(result['selected']),'private_final_benchmark_used':False,'selected_utc':utc(),'limitations':['Development diagnostics only; same 25 seen cases, correlated families, AI-assisted scoring','NLL diagnostic only; exact primary tie prefers persona-only control','Audit adjudicates comparative errors without changing frozen grades']})
    out=Path(out);out.mkdir(parents=True,exist_ok=False);write_json(out/'selection.json',result);write_jsonl(out/'serious_error_flags.jsonl',flags);write_jsonl(out/'paired_case_scores.jsonl',[{'item_id':i,'primary_behavior':k[i]['primary_behavior'],'family_ids':k[i]['family_ids'],'arms':{a:by[a][i]['scores'] for a in by}} for i in k]);write_json(out/'audit_template.json',template)
    if audit:shutil.copyfile(audit,out/'owner_approved_audit.json')
    print(json.dumps(result,indent=2));return result

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['packet','freeze','select']);p.add_argument('--original',required=True);p.add_argument('--run',required=True);p.add_argument('--out',required=True);p.add_argument('--scores');p.add_argument('--provenance');p.add_argument('--score-dir');p.add_argument('--audit');a=p.parse_args()
    if a.mode=='packet':packet(a.original,a.run,a.out)
    elif a.mode=='freeze':require(a.scores and a.provenance,'Scores and provenance required');freeze(a.original,a.run,a.scores,a.provenance,a.out)
    else:require(a.score_dir,'Score directory required');select(a.original,a.run,a.score_dir,a.out,a.audit)
if __name__=='__main__':main()
