#!/usr/bin/env python3
"""Rebuild approved freeze from exact public inputs; never open private Archive A."""
import argparse, collections, json, sys, tarfile, zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'runtime'))
from common import *
ROOT=Path(__file__).resolve().parent

def readzip(p):
    with zipfile.ZipFile(p) as z:
        require(z.testzip() is None,'ZIP CRC error'); names=z.namelist();require(len(names)==len(set(names)),'Duplicate archive names');b={n:z.read(n) for n in names}
    listed={n:h for h,n in (l.split(maxsplit=1) for l in b['SHA256SUMS.txt'].decode().splitlines() if l.strip())}
    require(set(listed)==set(b)-{'SHA256SUMS.txt'},'ZIP manifest mismatch '+str(p));require(all(digest(b[n])==h for n,h in listed.items()),'ZIP checksum failure '+str(p));return b

def rows(b):return [json.loads(l) for l in b.decode().splitlines() if l.strip()]
def compile(inputs,out,keys):
    inputs=Path(inputs);out=Path(out);a=readzip(inputs/'s2_v1_intermediate_owner_review_v1_0.zip');public=readzip(inputs/'S2_v1_Archive_B_PUBLIC_TRAINING_CONTROL_APPROVED_FROZEN.zip')
    require(digest(a['eligible_manifest.jsonl'])==APPROVED_MANIFEST,'Manifest not authorized')
    require(a['public_training_exclusions_v1.json']==public['public_training_exclusions_v1.json'],'Public exclusions mismatch')
    exclusions=json.loads(a['public_training_exclusions_v1.json']);require(exclusions['status']=='APPROVED_AND_FROZEN','Exclusions not frozen')
    report=json.loads(a['intake_report.json']); ledger=inputs/'s2_v1_release_ledger_v1_0.jsonl';require(sha(ledger)==report['ledger_sha256'],'Ledger hash');ld=unique(load(ledger));require(len(ld)==396,'Ledger count')
    submissions={};status_counts=collections.Counter();batch_receipts=[]
    for batch in report['screening_batches']:
        z=readzip(inputs/batch['package']); raw=z['private_screen_candidates.jsonl'];require(digest(raw)==batch['submitted_payload_file_sha256'],'Screen package digest mismatch');res=inputs/batch['result'];require(sha(res)==batch['result_sha256'],'Screen result hash mismatch');p=unique(rows(raw));r=unique(load(res));require(set(p)==set(r) and len(r)==batch['count'],'Screen ID mismatch')
        for i,x in p.items():
            require(i not in submissions and set(r[i])=={'candidate_id','status'} and r[i]['status'] in ('PASS','HOLD','BLOCK'),'Screen schema/duplicate');h=payload_sha(x);s=r[i]['status'];require(ld[i]['candidate_sha256']==h and ld[i]['private_screen']==s,'Screen/ledger mismatch');submissions[i]=(h,s);status_counts[s]+=1
        batch_receipts.append({'package':batch['package'],'payload_sha256':digest(raw),'result_sha256':sha(res),'count':len(r)})
    require(len(submissions)==343 and dict(status_counts)==report['screening_counts'],'Screen totals mismatch')
    manifest=unique(rows(a['eligible_manifest.jsonl']));selected={};splits={};fams={};ancs={};sequences={'user_turns':set(),'assistant_targets':set()};intervals=[];compiled={};source_hashes={};source_count=0
    mask_ids=set(unique(load(inputs/'s2_v1_reviewed_mask_plan_pending_implementation.jsonl')))
    blocked=set(exclusions['blocked_candidate_ids'])|set(exclusions['opaque_family_ids']);system=a['matched_no_rag_prompt.txt'].decode().strip()
    with tarfile.open(inputs/'s2_source_verification_v0_1.tar.gz','r:gz') as tar:
        for split,n in [('train',153),('development',25)]:
            candidates=rows(a[f'eligible_{split}_candidates.jsonl']);require(len(candidates)==n,'Split count');compiled[split]=[]
            for x in candidates:
                i=x['candidate_id'];h=payload_sha(x);require(i not in selected and i in manifest and i not in mask_ids,'Duplicate/unapproved/mask-dependent ID '+i);selected[i]=h;require(submissions[i]==(h,'PASS'),'Screen not passed');l=ld[i];require(l['semantic_decision'] in ('APPROVE','APPROVE_PRIOR_TARGET') and l['disposition']=='SEMANTIC_AND_PRIVATE_PASS_PENDING_OWNER','Semantic not approved');m=manifest[i];require(m['candidate_sha256']==h and m['split_provisional']==x['split_provisional']==split+'_candidate' and m['primary_behavior']==x['primary_behavior'] in BEHAVIORS,'Manifest payload mismatch')
                require(x['kind']=='SFT' and 'DELIBERATE_INITIAL_ASSISTANT_ERROR' not in x['generation_specification'],'Unsupported kind/error history');require(not (set([i]+x['ancestor_ids']+x['family_ids']+[x['origin']])&blocked),'Public identifier block');require(x['family_ids'],'Missing family')
                for field,seen in [('family_ids',fams),('ancestor_ids',ancs)]:
                    for v in x[field]:require(seen.setdefault(v,split)==split,'Cross split '+field)
                u,t=x['user_turns'],x['assistant_targets'];require(1<=len(u)==len(t)<=4 and all(isinstance(v,str) and v.strip() for v in u+t),'Turn mismatch')
                for field,vals in [('user_turns',u),('assistant_targets',t)]:
                    seq=tuple(norm(v) for v in vals);require(seq not in sequences[field],'Duplicate sequence');sequences[field].add(seq)
                if x['source_basis']=='SELF_CONTAINED':require(not x['source_refs'] and not x['context_texts'],'Unexpected source refs')
                else:
                    require(x['source_basis']=='SOURCE_GROUNDED' and len(x['source_refs'])==1 and x['context_texts'],'Source metadata missing');r=x['source_refs'][0];sid=r['source_id'];require(re.fullmatch(r'[a-z0-9_]+',sid),'Unsafe source ID');raw=tar.extractfile('data/sources/normalized/'+sid+'.txt').read();text=raw.decode();s,e=r['start'],r['end_exclusive'];require(digest(raw)==r['source_sha256'] and 0<=s<e<=len(text) and text[s:e]==x['context_texts'][-1],'Exact source mismatch '+i);require(all(v in text[s:e] for v in x['context_texts']),'Context not in source');source_count+=1;source_hashes[sid]=digest(raw)
                    for b in exclusions['blocked_source_intervals']:
                        if b['source_id']==sid:require(b['source_sha256']==r['source_sha256'] and max(s,b['start'])>=min(e,b['end_exclusive']),'Blocked interval')
                    for sid2,s2,e2,sp in intervals:require(sid2!=sid or sp==split or max(s,s2)>=min(e,e2),'Cross-split source interval')
                    intervals.append((sid,s,e,split))
                msg=[{'role':'system','content':system}];
                for user,assistant in zip(u,t):msg.extend([{'role':'user','content':user},{'role':'assistant','content':assistant}])
                compiled[split].append({'example_id':i,'candidate_sha256':h,'split':split,'primary_behavior':x['primary_behavior'],'family_ids':x['family_ids'],'messages':msg,'supervised_assistant_turns':list(range(1,len(u)+1))})
    require(set(selected)==set(manifest)=={i for i,(h,s) in submissions.items() if s=='PASS'},'Selected set mismatch')
    require(source_count==59 and len(source_hashes)==7,'Source verification counts mismatch')
    k=unique(load(keys),'item_id');require(set(k)=={x['example_id'] for x in compiled['development']},'Scoring keys mismatch')
    for x in compiled['development']:
        r=k[x['example_id']];require(r['candidate_sha256']==x['candidate_sha256'] and r['primary_behavior']==x['primary_behavior'] and len(r['turns'])==(len(x['messages'])-1)//2,'Key lineage mismatch')
    approval={'status':'PROJECT_OWNER_APPROVED','approval_type':'explicit user approval in project conversation; AI-assisted review, not independent human annotation','approved_manifest_sha256':APPROVED_MANIFEST,'counts':{'train':153,'development':25},'approved_configuration_and_development_protocol':True,'withhold_mask_dependent':True,'approval_text':(ROOT/'local_review/owner_approval_text.txt').read_text().strip()}
    config=json.loads(a['proposed_training_config.json']);config['status']='OWNER_APPROVED';config['selection_metric']='family_weighted_primary_behavior_development';
    out.mkdir(parents=True,exist_ok=False)
    for name in ('eligible_manifest.jsonl','matched_no_rag_prompt.txt','public_training_exclusions_v1.json'):(out/name).write_bytes(a[name])
    (out/'public_manifest_v1.json').write_bytes(public['public_manifest_v1.json']);write_json(out/'owner_approval.json',approval);write_json(out/'config.json',config)
    for split,rs in compiled.items():write_jsonl(out/(split+'.jsonl'),rs)
    write_jsonl(out/'development_prompts.jsonl',[{'item_id':x['example_id'],'user_turns':[v['content'] for v in x['messages'] if v['role']=='user']} for x in compiled['development']])
    m={'status':'FROZEN_PROJECT_OWNER_APPROVED_INTERMEDIATE_S2_V1','eligible_manifest_sha256':APPROVED_MANIFEST,'counts':{'train':153,'development':25},'source_hashes':source_hashes,'source_references_verified':source_count,'screening_counts':dict(status_counts),'screening_receipts':batch_receipts,'ledger_sha256':sha(ledger),'development_keys_sha256':sha(keys),'development_protocol_sha256':digest(a['PROPOSED_DEVELOPMENT_PROTOCOL.md']),'files':{p.name:sha(p) for p in out.iterdir()},'compiler_sha256':sha(__file__),'implementation_hashes':{n:sha(ROOT/'runtime'/n) for n in ('common.py','train_qlora.py','development_inference.py','local_snapshot_v0_5_1.py')},'development_scoring_code_sha256':sha(ROOT/'local_review/score_and_select.py'),'development_reviewer_instructions_sha256':sha(ROOT/'local_review/REVIEWER_INSTRUCTIONS.md'),'limitations':['AI-assisted semantic and private screening decisions; no independent human annotation','No private evaluator material read','Declared families and known source spans do not prove semantic independence','All eight error-history examples withheld']}
    write_json(out/'freeze_manifest.json',m);verify_frozen(out);print('FREEZE_PASS',sha(out/'freeze_manifest.json'))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--inputs',required=True);p.add_argument('--output',required=True);p.add_argument('--keys',default=str(ROOT/'local_review/development_keys.jsonl'));a=p.parse_args();compile(a.inputs,a.output,a.keys)
