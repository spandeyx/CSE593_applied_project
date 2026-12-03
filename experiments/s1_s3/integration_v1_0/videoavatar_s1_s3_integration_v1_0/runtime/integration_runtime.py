#!/usr/bin/env python3
"""Shared S1/S3 runtime, preserving original retriever and checkpoint artifacts."""
from __future__ import annotations
import argparse
import csv
import gc
import importlib
import json
import os
import random
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
from integration_core import (SPEC, POLICY, HERE, Backend, InputBudgetError, SOURCE_REQUEST,
    sha, digest, require, run_turn, extend_history, verified_hit, inspect_answer, exposed_sources, speech)

os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')

def obj(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def dump(p,x):
    with Path(p).open('x',encoding='utf-8') as f: json.dump(x,f,indent=2,ensure_ascii=False,sort_keys=True);f.write('\n')
def append(f,x): f.write(json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n');f.flush()
def load_rows(p): return [json.loads(s) for s in Path(p).read_text(encoding='utf-8').splitlines() if s.strip()]
def utc(): return datetime.now(timezone.utc).isoformat()
def code_hashes(): return {p.name:sha(p) for p in sorted(HERE.iterdir()) if p.suffix in ('.py','.json')}

class Context:
    def __init__(self,repo,cache):
        self.repo=Path(repo).resolve(); self.cache=Path(cache).expanduser().resolve()
        self.snapshot=self.cache/SPEC['snapshot_rel'];self.adapter=self.repo/SPEC['adapter_rel']
        pins=obj(HERE/'legacy_pins.json')
        for rel,expected in pins.items(): require(sha(self.repo/rel)==expected,'Legacy code pin mismatch: '+rel)
        for rel in ('src/inference','src/retrieval','src/corpus_structure'):
            sys.path.insert(0,str(self.repo/rel))
        self.legacy=importlib.import_module('s1_source_aware_chat_v0_3_2')
        # Verify imported module really came from the requested repository, not CWD.
        require(Path(self.legacy.__file__).resolve()==self.repo/'src/inference/s1_source_aware_chat_v0_3_2.py','Wrong imported S1 runtime')
        cfg,prompt,old_pins,effective=self.legacy.checked_context(self.repo)
        for key in ('model_id','model_revision','seed','max_input_tokens','max_new_tokens','do_sample','candidate_k'):
            require(cfg[key]==SPEC[key], 'Frozen generation/config mismatch: '+key)
        require(cfg['top_k']==SPEC['primary_k'],'Top-k mismatch')
        idx_path=self.repo/self.legacy.expansion.INDEX_REL
        require(sha(idx_path)==SPEC['canonical_index_sha256'],'Expanded index hash mismatch')
        self.index=self.legacy.checked_expanded_index(self.repo,idx_path)
        require(self.index['input_file_sha256']==SPEC['canonical_input_sha256'] and self.index['passage_count']==SPEC['passages'],'Corpus mismatch')
        self.registry=self.legacy.load_registry(self.repo,self.index)
        require(self.registry['source_count']==SPEC['sources'] and self.registry['registry_sha256']==SPEC['source_registry_sha256'],'Registry mismatch')
        self.by_id={d['passage_id']:d for d in self.index['documents']};require(len(self.by_id)==SPEC['passages'],'Duplicate evidence ID')
        # Same source-aware prompt for BOTH arms, with stale arm-specific declarations removed.
        old='S1 has access to explicitly supplied canonical passage excerpts and deterministic internal passage citations, but NO DAPT, NO persona SFT, and NO P1A semantic classifier lookup.'
        new='This grounded dialogue configuration has access to supplied canonical passage excerpts and deterministic internal passage citations; no DAPT or P1A semantic classifier lookup is used.'
        require(prompt.count(old)==1,'Original source access clause drift')
        self.system=prompt.replace(old,new)+'\n\n'+POLICY
        self.cfg=cfg;self.old_pins=old_pins
        require(self.snapshot.is_dir() and (self.snapshot/'config.json').is_file() and (self.snapshot/'tokenizer_config.json').is_file(),'Pinned offline model snapshot missing')
        require(obj(self.snapshot/'config.json').get('model_type')=='qwen3','Unexpected model architecture')
        self.verify_adapter()
    def verify_adapter(self):
        p=self.adapter;train=p.parent/'result.json'
        require(sha(train)==SPEC['training_result_sha256'],'Continuation training result hash mismatch')
        t=obj(train);require(t['status']=='ABILITY_TRAIN_COMPLETE' and t['arms']['ability_recovery']['adapter_hash_manifest_sha256']==SPEC['adapter_manifest_sha256'],'Unexpected training lineage')
        manifest=p/'adapter_file_hashes.json';require(sha(manifest)==SPEC['adapter_manifest_sha256'],'Adapter manifest hash mismatch')
        files=obj(manifest);require({'adapter_config.json','adapter_model.safetensors'}<=set(files),'Missing adapter files')
        actual={str(x.relative_to(p)) for x in p.rglob('*') if x.is_file() and x.name!='adapter_file_hashes.json'}
        require(actual==set(files),'Unexpected adapter directory contents')
        for name,h in files.items():
            f=(p/name).resolve();require(f.is_relative_to(p.resolve()) and sha(f)==h,'Adapter file hash mismatch: '+name)
        ac=obj(p/'adapter_config.json');require(ac['peft_type']=='LORA' and ac['r']==16 and ac['lora_alpha']==32 and ac.get('lora_dropout')==.05 and ac.get('bias','none')=='none' and not ac.get('modules_to_save'),'Unexpected adapter configuration')
        require(set(ac['target_modules'])=={'q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'},'Unexpected LoRA projections')
        require(not ac.get('use_rslora',False) and not ac.get('use_dora',False) and not ac.get('rank_pattern') and not ac.get('alpha_pattern'),'Unexpected LoRA scaling variant')
        return SPEC['adapter_manifest_sha256']
    def identity(self):
        return {'spec_sha256':sha(HERE/'integration_spec.json'),'runtime_files':code_hashes(),'legacy_pins':obj(HERE/'legacy_pins.json'),'legacy_context_pins':self.old_pins,'system_prompt_sha256':digest(self.system),'model_id':SPEC['model_id'],'model_revision':SPEC['model_revision'],'canonical_index_sha256':SPEC['canonical_index_sha256'],'canonical_input_sha256':SPEC['canonical_input_sha256'],'registry_sha256':SPEC['source_registry_sha256'],'adapter_manifest_sha256':SPEC['adapter_manifest_sha256'],'adapter_status':SPEC['adapter_status'],'generation':{k:SPEC[k] for k in ('precision','do_sample','seed','max_input_tokens','max_new_tokens','max_attempts','adapter_strength')},'scenario_sha256':sha(HERE/'scenarios.json')}
    def retrieve(self,q,h): return self.legacy.retrieve(self.index,q,h,self.cfg,self.registry)
    def risk(self,answer,hits,reached): return self.legacy.quality.inspect(answer,hits,reached)

class HFBackend:
    """Current pinned backend. Alternative backends must be validated separately."""
    def __init__(self,ctx,arm):
        import torch,transformers
        from transformers import AutoModelForCausalLM,AutoTokenizer
        self.ctx=ctx;self.arm=arm;self.torch=torch
        require(torch.cuda.is_available() and torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported(),'One BF16 CUDA GPU required')
        random.seed(SPEC['seed']);torch.manual_seed(SPEC['seed']);torch.cuda.manual_seed_all(SPEC['seed'])
        kw=dict(local_files_only=True,trust_remote_code=False)
        self.tokenizer=AutoTokenizer.from_pretrained(str(ctx.snapshot),use_fast=True,**kw)
        dtype_kw={'dtype' if int(transformers.__version__.split('.')[0])>=5 else 'torch_dtype':torch.bfloat16}
        self.model=AutoModelForCausalLM.from_pretrained(str(ctx.snapshot),**kw,**dtype_kw,device_map={'':0})
        require(not getattr(self.model,'is_loaded_in_4bit',False) and self.model.get_input_embeddings().weight.dtype==torch.bfloat16,'Expected BF16 base')
        self.model.requires_grad_(False);self.model.eval()
        self.versions={'torch':torch.__version__,'transformers':transformers.__version__,'gpu':torch.cuda.get_device_name(0)}
        self.probes={}
        if arm=='S3':
            import peft
            from peft import PeftModel
            self.versions['peft']=peft.__version__
            ctx.verify_adapter()
            base=self.probe()
            self.model=PeftModel.from_pretrained(self.model,str(ctx.adapter),adapter_name='default',is_trainable=False,local_files_only=True)
            self.model.eval()
            require(not any(p.requires_grad for p in self.model.parameters()),'Unexpected trainable parameters')
            layers=[m for m in self.model.modules() if hasattr(m,'lora_A') and 'default' in m.lora_A]
            require(len(layers)==252 and all(not m.merged and float(m.scaling['default'])==2.0 for m in layers),'Adapter layer count/scaling mismatch')
            with self.model.disable_adapter(): disabled=self.probe()
            active=self.probe(); zero=self.delta(base,disabled);nonzero=self.delta(base,active)
            require(zero<=.02 and nonzero>.02,'Adapter numerical activation/disable probe failed')
            self.probes={'scaled_layers':len(layers),'disabled_max_abs_delta':zero,'enabled_max_abs_delta':nonzero}
        else: self.probes={'adapter_loaded':False}
        print(arm,'MODEL_READY',self.versions,self.probes,flush=True)
    def prepare(self,system,history,payload):
        try: prompt,_,n,dropped=self.ctx.legacy.s0.prepare_prompt(self.tokenizer,system,history,payload,SPEC['max_input_tokens'])
        except ValueError as exc:
            if 'limit' in str(exc) and 'tokens' in str(exc): raise InputBudgetError(str(exc)) from exc
            raise
        return {'prompt':prompt,'input_tokens':n,'dropped_oldest_pairs':dropped,'prompt_sha256':digest(prompt)}
    def generate(self,p):
        torch=self.torch; inputs=self.tokenizer(p['prompt'],return_tensors='pt',add_special_tokens=False)
        inputs={k:v.to(self.model.device) for k,v in inputs.items()}
        require(inputs['input_ids'].shape[1]==p['input_tokens'],'Prompt token mismatch')
        torch.cuda.synchronize();start=time.monotonic()
        with torch.inference_mode(): out=self.model.generate(**inputs,do_sample=False,max_new_tokens=SPEC['max_new_tokens'],use_cache=True,pad_token_id=self.tokenizer.eos_token_id)
        torch.cuda.synchronize();v=out[0,inputs['input_ids'].shape[1]:]
        return {'raw':self.tokenizer.decode(v,skip_special_tokens=True).strip(),'generated_tokens':len(v),'generation_reached_limit':len(v)>=SPEC['max_new_tokens'],'elapsed_seconds':round(time.monotonic()-start,4)}
    def probe(self):
        t=self.torch; vals=[]
        for q in ('What distinguishes a definition from an example?','Explain the difference between knowledge and belief.'):
            p=self.prepare(self.ctx.system,[],q);inp=self.tokenizer(p['prompt'],return_tensors='pt',add_special_tokens=False)
            inp={k:v.to(self.model.device) for k,v in inp.items()}
            with t.inference_mode(): z=self.model(**inp,use_cache=False).logits[0,-1].float().cpu()
            require(t.isfinite(z).all().item(),'Non-finite probe logits');vals.append(z)
        return vals
    @staticmethod
    def delta(a,b):return max(float((x-y).abs().max()) for x,y in zip(a,b))
    def close(self):
        del self.model;gc.collect();self.torch.cuda.empty_cache()

def choose_mode(q,history):
    if SOURCE_REQUEST.search(q): return 'source'
    # Conservative contextual carry-over for ordinary follow-ups to a source question.
    if history and SOURCE_REQUEST.search(history[-2]['content']):return 'source'
    return 'inquiry'

def handle(ctx,backend,history,q,mode):
    if mode=='auto': mode=choose_mode(q,history)
    r=ctx.retrieve(q,history)
    if r['interpretation'].get('explicit_source_ids'):mode='source'
    turn=run_turn(backend,ctx.system,history,q,mode,r,ctx.by_id,ctx.risk)
    return turn,extend_history(history,turn)

def display(t):
    print('\nSocrates >',t['speech_text'],flush=True)
    print('Status:',t['status'],'| attempts:',len(t['attempts']),flush=True)
    for h in t['citations']:
        print(h['marker'],h['work'],h['passage_id'],h['speaker'],'\n',h['excerpt'],flush=True)
    if t['retrieved_evidence_not_claim_certified']:
        print('Retrieved evidence only (not citations supporting an answer):',flush=True)
        for h in t['retrieved_evidence_not_claim_certified']:print(h['work'],h['passage_id'],'\n',h['excerpt'],flush=True)

def audit(ctx,rows):
    scenarios=obj(HERE/'scenarios.json');keys={(a,s['id'],i+1):u for a in ('S1','S3') for s in scenarios for i,u in enumerate(s['turns'])}
    got={};stats={a:{'turns':0,'grounded_candidates':0,'inquiry_candidates':0,'partial_grounded':0,'fallbacks':0,'attempts':0,'generation_limits':0,'normalizations':0} for a in ('S1','S3')}
    for row in rows:
        k=(row['arm'],row['scenario_id'],row['turn_index']);require(k in keys and k not in got,'Duplicate/unexpected turn');got[k]=row
        require(row['user']==keys[k]['user'],'Question mismatch');require(0<=len(row['attempts'])<=SPEC['max_attempts'],'Retry limit violated')
        for name in ('primary_evidence','adjacent_candidates','provided_evidence','citations','retrieved_evidence_not_claim_certified'):
            for h in row[name]:verified_hit(h,ctx.by_id)
        require(row['provided_evidence'][:len(row['primary_evidence'])]==row['primary_evidence'],'Primary evidence changed')
        require(row['provided_evidence'][len(row['primary_evidence']):]==row['adjacent_candidates'][:len(row['provided_evidence'])-len(row['primary_evidence'])],'Supplemental evidence changed')
        for j,a in enumerate(row['attempts'],1):
            require(a['attempt']==j,'Attempt numbering mismatch');require(0<a['input_tokens']<=SPEC['max_input_tokens'] and 0<=a['generated_tokens']<=SPEC['max_new_tokens'],'Generation budget violation')
            calc=inspect_answer(a['raw'],row['provided_evidence'],row['mode'],a['generation_reached_limit'],ctx.risk,row['source_interpretation'].get('explicit_source_ids',[]))
            require(calc==a['validation'],'Recorded validation differs from replay')
        if row['status']=='EVIDENCE_ONLY_FALLBACK':require(not row['citations'] and 'chosen_attempt' not in row,'Fallback presented as cited answer')
        else:
            a=row['attempts'][row['chosen_attempt']-1];v=a['validation'];require(v['status']==row['status'] and v['status']!='REJECTED','Chosen response invalid')
            require(row['citations']==exposed_sources(row['provided_evidence'],v['candidate_refs']),'Citation trace differs')
            expected=v['normalized_answer'];
            if row['status']=='PARTIAL_GROUNDED' and not expected.startswith('LIMITED EVIDENCE:'):expected='LIMITED EVIDENCE: '+expected
            require(row['answer_text']==expected,'Chosen answer changed')
        require('[E' not in row['speech_text'],'Citation marker leaked to speech')
        require(row['speech_text']==speech(row['answer_text']),'Speech text differs from accepted answer')
        d=stats[row['arm']];d['turns']+=1;d[{'GROUNDED_CANDIDATE':'grounded_candidates','INQUIRY_CANDIDATE':'inquiry_candidates','PARTIAL_GROUNDED':'partial_grounded','EVIDENCE_ONLY_FALLBACK':'fallbacks'}[row['status']]]+=1
        d['attempts']+=len(row['attempts']);d['generation_limits']+=sum(a['generation_reached_limit'] for a in row['attempts']);d['normalizations']+=sum(len(a['validation']['normalization_edits']) for a in row['attempts'])
    require(set(got)==set(keys),'Incomplete paired coverage')
    # Retrieval is based on user history. Confirm primary & candidate context identity
    # across arms; actual supplemental context may shrink when input budget is reached.
    pairs=[]
    for s in scenarios:
        for i,u in enumerate(s['turns'],1):
            a,b=(got[(arm,s['id'],i)] for arm in ('S1','S3'))
            require(a['primary_evidence']==b['primary_evidence'] and a['adjacent_candidates']==b['adjacent_candidates'] and a['mode']==b['mode'],'Unmatched retrieval evidence')
            require(a['provided_evidence']==b['provided_evidence'],'Unmatched supplied evidence')
            pairs.append({'scenario_id':s['id'],'turn_index':i,'same_evidence':True,'S1_status':a['status'],'S3_status':b['status']})
    functional={}
    for arm in ('S1','S3'):
        ar=[r for r in rows if r['arm']==arm]
        functional[arm]={'has_complete_grounded_source_candidate':any(r['mode']=='source' and r['status']=='GROUNDED_CANDIDATE' for r in ar),'has_nonfallback_inquiry_candidate':any(r['mode']=='inquiry' and r['status'] in ('INQUIRY_CANDIDATE','GROUNDED_CANDIDATE') for r in ar)}
    return {'status':'MECHANICAL_INTEGRATION_COMPLETE_SEMANTIC_REVIEW_PENDING','functional_screen':functional,'minimum_functional_candidates_present':all(all(x.values()) for x in functional.values()),'arms':stats,'paired_turns':len(pairs),'matched_evidence':all(p['same_evidence'] for p in pairs),'pairs':pairs,'limitations':['No claim-level entailment certification.','The two old regression questions are reused; not independent generalization evidence.','No private benchmark used.','Fallbacks and partial answers are separate outcomes, not successful complete grounded answers.','S3 adapter is experimental; failed standalone S2 qualification.']}

def review_csv(path,rows):
    fields=['arm','scenario_id','turn_index','user','status','answer_text','cited_evidence_json','provided_evidence_json','semantic_faithfulness','speaker_and_stance','reasoning','instruction_compliance','review_notes']
    with path.open('x',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
        for r in rows:
            w.writerow({k:r[k] for k in fields[:6]}|{'cited_evidence_json':json.dumps(r['citations'],ensure_ascii=False),'provided_evidence_json':json.dumps(r['provided_evidence'],ensure_ascii=False)})

def compare(ctx,out):
    scenarios=obj(HERE/'scenarios.json');require(len(scenarios)==6 and sum(len(s['turns']) for s in scenarios)==8,'Scenario coverage changed')
    out.mkdir(parents=True,exist_ok=False);dump(out/'run_metadata.json',dict(ctx.identity(),started_utc=utc(),arms=['S1','S3']))
    rows=[];probes={};versions={}
    with (out/'transcripts.jsonl').open('x',encoding='utf-8') as f:
        for arm in ('S1','S3'):
            backend=HFBackend(ctx,arm);probes[arm]=backend.probes;versions[arm]=backend.versions
            try:
                for s in scenarios:
                    hist=[]
                    for i,u in enumerate(s['turns'],1):
                        turn,hist=handle(ctx,backend,hist,u['user'],u['mode']);row=dict(turn,arm=arm,scenario_id=s['id'],turn_index=i)
                        append(f,row);rows.append(row);print(arm,s['id'],i,turn['status'],flush=True)
            finally:backend.close()
    require(all(versions['S1'][k]==versions['S3'][k] for k in ('torch','transformers','gpu')),'Software/hardware mismatch')
    ctx.verify_adapter();require(sha(ctx.repo/ctx.legacy.expansion.INDEX_REL)==SPEC['canonical_index_sha256'],'Index changed during run')
    report=audit(ctx,rows);dump(out/'mechanical_audit.json',report);review_csv(out/'semantic_review.csv',rows)
    result={'status':'S1_S3_GENERATED_AND_MECHANICALLY_AUDITED','semantic_status':'PENDING','arms':['S1','S3'],'scenarios_per_arm':6,'turns_per_arm':8,'total_turns':len(rows),'probes':probes,'versions':versions,'summary':report['arms'],'minimum_functional_candidates_present':report['minimum_functional_candidates_present'],'files':{n:sha(out/n) for n in ('run_metadata.json','transcripts.jsonl','mechanical_audit.json','semantic_review.csv')},'finished_utc':utc()}
    dump(out/'result.json',result);print(json.dumps(result,indent=2),flush=True)

def chat(ctx,out,arm,mode,max_turns):
    out.mkdir(parents=True,exist_ok=False);b=HFBackend(ctx,arm)
    dump(out/'run_metadata.json',dict(ctx.identity(),arm=arm,versions=b.versions,probes=b.probes,started_utc=utc()))
    history=[];turns=0
    try:
        with (out/'transcripts.jsonl').open('x',encoding='utf-8') as f:
            while turns<max_turns:
                try:q=input('\nYou > ').strip()
                except EOFError:break
                if not q:continue
                if q.lower() in ('/exit','/quit'):break
                if q.lower()=='/reset':history=[];append(f,{'event':'reset','time_utc':utc()});continue
                t,history=handle(ctx,b,history,q,mode);turns+=1;append(f,dict(t,arm=arm,turn_index=turns));display(t)
    finally:b.close();ctx.verify_adapter()
    dump(out/'result.json',{'status':'CHAT_COMPLETE_NOT_SEMANTICALLY_CERTIFIED','arm':arm,'turns':turns,'transcript_sha256':sha(out/'transcripts.jsonl')})

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('command',choices=['preflight','compare','chat','audit']);p.add_argument('--repo-root',required=True);p.add_argument('--cache-dir',required=True);p.add_argument('--output');p.add_argument('--run');p.add_argument('--arm',choices=['S1','S3'],default='S1');p.add_argument('--mode',choices=['auto','source','inquiry'],default='auto');p.add_argument('--max-turns',type=int,default=8);a=p.parse_args()
    if a.command in ('compare','chat','audit') and not a.output:p.error('--output is required')
    if a.command=='audit' and not a.run:p.error('--run is required')
    require(a.max_turns>0,'max-turns must be positive');ctx=Context(a.repo_root,a.cache_dir)
    if a.command=='preflight':
        import importlib.util
        for name in ('torch','transformers','peft','safetensors'):require(importlib.util.find_spec(name) is not None,'Missing '+name+' in chosen Python environment')
        print(json.dumps(dict(ctx.identity(),status='S1_S3_CPU_PREFLIGHT_PASS',passages=len(ctx.by_id),sources=ctx.registry['source_count']),indent=2));return
    if a.command=='compare': compare(ctx,Path(a.output))
    elif a.command=='chat':chat(ctx,Path(a.output),a.arm,a.mode,a.max_turns)
    else:
        r=Path(a.run);result=obj(r/'result.json');require(result['status']=='S1_S3_GENERATED_AND_MECHANICALLY_AUDITED','Run not complete')
        for name,h in result['files'].items():require(sha(r/name)==h,'Run artifact hash mismatch')
        meta=obj(r/'run_metadata.json');require(all(meta[k]==v for k,v in ctx.identity().items()),'Runtime lineage mismatch')
        report=audit(ctx,load_rows(r/'transcripts.jsonl'));require(report==obj(r/'mechanical_audit.json'),'Audit reproduction mismatch')
        dump(Path(a.output),report);print('S1_S3_AUDIT_REPRODUCED')
if __name__=='__main__':main()
