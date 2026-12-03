#!/usr/bin/env python3
"""Minimal no-RAG conversational foundation. No training, routing, or semantic filters."""
from __future__ import annotations
import argparse, gc, hashlib, json, os, random, sys, time
from pathlib import Path
from datetime import datetime, timezone

HERE=Path(__file__).resolve().parent
SPEC=json.loads((HERE/'foundation_spec.json').read_text())

def require(ok,message):
    if not ok: raise ValueError(message)

def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''): h.update(block)
    return h.hexdigest()

def digest(obj):
    return hashlib.sha256(json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def utc(): return datetime.now(timezone.utc).isoformat()
def read(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def write(p,x):
    with Path(p).open('x',encoding='utf-8') as f: json.dump(x,f,ensure_ascii=False,indent=2,sort_keys=True);f.write('\n')
def record(f,x):
    f.write(json.dumps(x,ensure_ascii=False,sort_keys=True)+'\n');f.flush();os.fsync(f.fileno())

def static_inputs():
    require(sha(HERE/'matched_no_rag_prompt.txt')==SPEC['prompt_sha256'],'Prompt hash mismatch')
    require(sha(HERE/'scenarios.json')==SPEC['scenarios_sha256'],'Scenario hash mismatch')
    p=(HERE/'matched_no_rag_prompt.txt').read_text(encoding='utf-8').strip()  # same effective prompt normalization as archived ability_eval.py
    cases=read(HERE/'scenarios.json')
    require(len(cases)==4 and len({s['id'] for s in cases})==4 and all(len(s['turns'])==6 and all(isinstance(u,str) and u.strip() for u in s['turns']) for s in cases),'Scenario coverage mismatch')
    return p,cases

def verify_adapter(p):
    # Port of the archived S1/S3 Context.verify_adapter, without retrieval dependencies.
    p=Path(p); train=p.parent/'result.json'; manifest=p/'adapter_file_hashes.json'
    require(sha(train)==SPEC['training_result_sha256'],'Training result hash mismatch')
    t=read(train);require(t['status']=='ABILITY_TRAIN_COMPLETE' and t['arms']['ability_recovery']['adapter_hash_manifest_sha256']==SPEC['adapter_manifest_sha256'],'Unexpected training lineage')
    require(sha(manifest)==SPEC['adapter_manifest_sha256'],'Adapter manifest hash mismatch')
    files=read(manifest);require({'adapter_config.json','adapter_model.safetensors'}<=set(files),'Missing adapter files')
    actual={str(x.relative_to(p)) for x in p.rglob('*') if x.is_file() and x!=manifest}
    require(actual==set(files),'Unexpected adapter directory contents')
    for name,h in files.items():
        f=(p/name).resolve();require(f.is_relative_to(p.resolve()) and sha(f)==h,'Adapter file hash mismatch: '+name)
    c=read(p/'adapter_config.json')
    require(c['peft_type']=='LORA' and c['r']==16 and c['lora_alpha']==32 and c.get('lora_dropout')==.05 and c.get('bias','none')=='none' and not c.get('modules_to_save'),'Adapter configuration mismatch')
    require(set(c['target_modules'])=={'q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj'},'Adapter target mismatch')
    require(not c.get('use_rslora',False) and not c.get('use_dora',False) and not c.get('rank_pattern') and not c.get('alpha_pattern'),'Adapter scaling variant mismatch')
    return SPEC['adapter_manifest_sha256']

def preflight(repo,cache,need_adapter=True):
    static_inputs()
    snap=Path(cache).expanduser().resolve()/SPEC['snapshot_rel']; adapter=Path(repo).resolve()/SPEC['adapter_rel']
    require(snap.is_dir(),'Pinned model snapshot missing')
    cfg=read(snap/'config.json');require(cfg.get('model_type')=='qwen3','Wrong architecture')
    require(cfg.get('max_position_embeddings',0)>=SPEC['max_input_tokens']+SPEC['max_new_tokens'],'Insufficient model context')
    require((snap/'tokenizer_config.json').is_file(),'Missing tokenizer config')
    weights=sorted(snap.glob('*.safetensors'));require(bool(weights) and all(x.is_file() for x in weights),'Missing model weights')
    if (snap/'model.safetensors.index.json').is_file():
        names=set(read(snap/'model.safetensors.index.json')['weight_map'].values());require(names=={x.name for x in weights},'Model shard index mismatch')
    fingerprints={x.name:sha(x) for x in sorted(snap.iterdir()) if x.is_file() and (x.suffix in ('.json','.jinja','.txt') and not x.name.startswith('README'))}
    return {'status':'FOUNDATION_CPU_PREFLIGHT_PASS','snapshot':str(snap),'model_id':SPEC['model_id'],'model_revision':SPEC['model_revision'],'snapshot_metadata_sha256':fingerprints,'model_shard_sizes':{x.name:x.stat().st_size for x in weights},'adapter':str(adapter) if need_adapter else None,'adapter_manifest_sha256':verify_adapter(adapter) if need_adapter else None,'adapter_status':SPEC['adapter_status'],'runtime_sha256':{p.name:sha(p) for p in sorted(HERE.iterdir()) if p.suffix in ('.py','.json','.txt') and p.name!='SHA256SUMS.txt'},'effective_system_prompt_sha256':digest(static_inputs()[0]),'spec':SPEC}

def messages(system,history,user):
    require(isinstance(system,str) and system.strip(),'Empty system prompt')
    require(isinstance(user,str) and user.strip(),'Empty user turn')
    require(len(history)%2==0,'Incomplete history pair')
    for i,m in enumerate(history):
        require(set(m)=={'role','content'} and m['role']==('user' if i%2==0 else 'assistant') and isinstance(m['content'],str) and bool(m['content'].strip()),'Malformed history')
    return [{'role':'system','content':system}]+[dict(m) for m in history]+[{'role':'user','content':user}]

def token_budget(ids,context):
    require(0<len(ids)<=SPEC['max_input_tokens'],'Input token budget exceeded; no history truncated')
    require(len(ids)+SPEC['max_new_tokens']<=context,'Model context exceeded')

def safe_input(msgs,special):
    for m in msgs:
        require(not any(s and s in m['content'] for s in special),'Literal model control token in message; input refused')

def prepare_tokens(tokenizer, msgs, context):
    require(bool(tokenizer.chat_template),'Native chat template missing')
    safe_input(msgs,set(tokenizer.all_special_tokens)|{'<|im_start|>','<|im_end|>','<|endoftext|>'})
    batch=tokenizer.apply_chat_template(msgs,tokenize=True,add_generation_prompt=True,return_dict=True,return_tensors='pt')
    require(batch['input_ids'].ndim==2 and batch['input_ids'].shape[0]==1,'Expected one tokenized message sequence')
    ids=batch['input_ids'][0].tolist();token_budget(ids,context)
    return {'inputs':batch,'ids':ids}


def tokenizer_preflight(identity,system):
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(identity['snapshot'],use_fast=True,local_files_only=True,trust_remote_code=False)
    context=int(read(Path(identity['snapshot'])/'config.json')['max_position_embeddings'])
    h=[{'role':'user','content':'Consider a simple premise.'},{'role':'assistant','content':'Let us examine it.'}]
    msgs=messages(system,h,'What follows?');p=prepare_tokens(tok,msgs,context)
    require(tok.eos_token_id is not None,'Missing tokenizer EOS')
    return {'template_sha256':digest(tok.chat_template),'probe_tokens':len(p['ids']),'probe_token_sha256':digest(p['ids']),'tokenizer_eos_id':tok.eos_token_id}


class Backend:
    def __init__(self,identity,arm,system):
        import torch,transformers
        from transformers import AutoModelForCausalLM,AutoTokenizer
        self.torch=torch;self.arm=arm
        require(arm in SPEC['arms'],'Unknown arm')
        require(torch.cuda.is_available() and torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported(),'One BF16 CUDA GPU required')
        random.seed(SPEC['seed']);torch.manual_seed(SPEC['seed']);torch.cuda.manual_seed_all(SPEC['seed'])
        kw=dict(local_files_only=True,trust_remote_code=False)
        self.tokenizer=AutoTokenizer.from_pretrained(identity['snapshot'],use_fast=True,**kw)
        require(bool(self.tokenizer.chat_template) and digest(self.tokenizer.chat_template)==identity['tokenizer_preflight']['template_sha256'],'Native chat template missing or changed')
        dtype_kw={'dtype' if int(transformers.__version__.split('.')[0])>=5 else 'torch_dtype':torch.bfloat16}
        self.model=AutoModelForCausalLM.from_pretrained(identity['snapshot'],device_map={'':0},**kw,**dtype_kw)
        self.context=int(self.model.config.max_position_embeddings)
        require(not getattr(self.model,'is_loaded_in_4bit',False) and self.model.get_input_embeddings().weight.dtype==torch.bfloat16,'Expected BF16 base')
        self.model.requires_grad_(False);self.model.eval()
        self.versions={'torch':torch.__version__,'transformers':transformers.__version__,'gpu':torch.cuda.get_device_name(0)}
        # Explicit decoding settings; preserve model-specific EOS list.
        self.probes={'adapter_loaded':False}
        if arm=='ADAPTED':
            import peft
            from peft import PeftModel
            self.versions['peft']=peft.__version__
            require(verify_adapter(identity['adapter'])==identity['adapter_manifest_sha256'],'Adapter changed')
            base=self.probe(system)
            self.model=PeftModel.from_pretrained(self.model,identity['adapter'],adapter_name='default',is_trainable=False,local_files_only=True)
            self.model.eval()
            require(not any(p.requires_grad for p in self.model.parameters()),'Unexpected trainable parameters')
            layers=[m for m in self.model.modules() if hasattr(m,'lora_A') and 'default' in m.lora_A]
            require(len(layers)==252 and all(not m.merged and float(m.scaling['default'])==2.0 for m in layers),'Adapter topology/scaling mismatch')
            with self.model.disable_adapter(): disabled=self.probe(system)
            active=self.probe(system)
            zero=max(float((a-b).abs().max()) for a,b in zip(base,disabled));change=max(float((a-b).abs().max()) for a,b in zip(base,active))
            require(zero<=.02 and change>.02,'Adapter activation probe failed')
            self.probes={'adapter_loaded':True,'scaled_layers':len(layers),'disabled_max_abs_delta':zero,'enabled_max_abs_delta':change}
        require(not any(p.requires_grad for p in self.model.parameters()),'Trainable parameter detected')
        self.generation_config=self.model.generation_config.to_dict()
        require(self.generation_config.get('eos_token_id') is not None,'Missing generation EOS')
        self.decode_args={'do_sample':False,'max_new_tokens':SPEC['max_new_tokens'],'use_cache':True,'num_beams':1,'num_return_sequences':1,'return_dict_in_generate':False,'output_scores':False,'pad_token_id':self.tokenizer.eos_token_id}
        require(self.decode_args['pad_token_id'] is not None,'Missing tokenizer EOS')

    def prepare(self,msgs):
        return prepare_tokens(self.tokenizer,msgs,self.context)

    def probe(self,system):
        t=self.torch;vals=[]
        for q in ('What distinguishes a definition from an example?','Explain the difference between knowledge and belief.'):
            p=self.prepare(messages(system,[],q));inp={k:v.to(self.model.device) for k,v in p['inputs'].items()}
            with t.inference_mode(): z=self.model(**inp,use_cache=False).logits[0,-1].float().cpu()
            require(t.isfinite(z).all().item(),'Nonfinite probe logits');vals.append(z)
        return vals

    def generate(self,p):
        t=self.torch;inp={k:v.to(self.model.device) for k,v in p['inputs'].items()}
        t.cuda.synchronize();start=time.monotonic()
        with t.inference_mode(): out=self.model.generate(**inp,**self.decode_args)
        t.cuda.synchronize();elapsed=time.monotonic()-start
        require(out.shape[0]==1 and out[0,:len(p['ids'])].tolist()==p['ids'],'Output prompt prefix mismatch')
        ids=out[0,len(p['ids']):].tolist();require(len(ids)<=SPEC['max_new_tokens'],'Output budget violated')
        return {'generated_ids':ids,'assistant':self.tokenizer.decode(ids,skip_special_tokens=True,clean_up_tokenization_spaces=False),'elapsed_seconds':round(elapsed,4)}

    def close(self):
        del self.model;gc.collect();self.torch.cuda.empty_cache()


def execute_turn(backend,system,history,user,arm,scenario,turn,log):
    msgs=messages(system,history,user)
    try:
        p=backend.prepare(msgs);ids=p['ids'];token_budget(ids,backend.context)
        gen=backend.generate(p);a=gen['assistant'];v=gen['generated_ids']
        require(isinstance(a,str) and isinstance(v,list) and len(v)<=SPEC['max_new_tokens'],'Invalid continuation record')
    except Exception as exc:
        record(log,{'arm':arm,'scenario_id':scenario,'turn':turn,'messages':msgs,'status':'ERROR','error_type':type(exc).__name__,'error':str(exc)})
        raise
    row={'arm':arm,'scenario_id':scenario,'turn':turn,'messages':msgs,'user':user,'assistant':a,'prompt_ids':ids,'prompt_token_sha256':digest(ids),'input_tokens':len(ids),'generated_tokens':len(v),'generated_ids':v,'elapsed_seconds':gen['elapsed_seconds'],'status':'EMPTY' if not a.strip() else ('LIMIT' if len(v)==SPEC['max_new_tokens'] else 'GENERATED'),'retrieval_calls':0,'attempts':1}
    record(log,row)
    require(a.strip(),'Empty continuation; stopped without invented answer')
    return history+[{'role':'user','content':user},{'role':'assistant','content':a}],row


def audit(rows,cases,system):
    expected={(a,c['id'],i+1) for a in SPEC['arms'] for c in cases for i in range(len(c['turns']))}
    seen={}; histories={}
    for r in rows:
        key=(r['arm'],r['scenario_id'],r['turn']);require(key in expected and key not in seen,'Unexpected or duplicate turn');seen[key]=r
        c=next(x for x in cases if x['id']==r['scenario_id']);u=c['turns'][r['turn']-1];h=histories.get(key[:2],[])
        require(r['turn']==len(h)//2+1 and r['messages']==messages(system,h,u) and r['user']==u,'Transcript history mismatch')
        require(r['status'] in ('GENERATED','LIMIT') and r['assistant'].strip() and r['retrieval_calls']==0 and r['attempts']==1,'Invalid delivered record')
        require(r['prompt_token_sha256']==digest(r['prompt_ids']) and len(r['prompt_ids'])==r['input_tokens'],'Prompt token integrity mismatch')
        require(0<r['input_tokens']<=SPEC['max_input_tokens'] and 0<r['generated_tokens']<=SPEC['max_new_tokens'] and r['generated_tokens']==len(r['generated_ids']) and (r['status']=='LIMIT')==(r['generated_tokens']==SPEC['max_new_tokens']),'Token count mismatch')
        histories[key[:2]]=h+[{'role':'user','content':u},{'role':'assistant','content':r['assistant']}]
    require(set(seen)==expected,'Incomplete suite coverage')
    for c in cases:
        require(seen[('BASE',c['id'],1)]['prompt_ids']==seen[('ADAPTED',c['id'],1)]['prompt_ids'],'First-turn paired prompts differ')
    return {'conversations':len(histories),'turns':len(rows),'limit_hits':{a:sum(r['status']=='LIMIT' for r in rows if r['arm']==a) for a in SPEC['arms']}}

def review_export(out,rows,cases):
    import secrets,csv
    groups=[];mapping=[]
    for arm in SPEC['arms']:
        for c in cases:
            bid=secrets.token_hex(12);rr=[r for r in rows if r['arm']==arm and r['scenario_id']==c['id']]
            groups.append({'blind_id':bid,'scenario_id':c['id'],'turns':[{k:r[k] for k in ('turn','user','assistant','status')} for r in rr]});mapping.append({'blind_id':bid,'arm':arm,'scenario_id':c['id']})
    random.SystemRandom().shuffle(groups)
    write(out/'review_conversations.json',groups);write(out/'arm_mapping_keep_separate.json',mapping)
    with (out/'review_scores.csv').open('x',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerow(['blind_id','scenario_id','turn','relevance','reasoning','retention','progression','fluency','behavior','serious_defect','notes'])
        for g in groups:
            for r in g['turns']:w.writerow([g['blind_id'],g['scenario_id'],r['turn']]+['']*8)


def main():
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['preflight','suite','chat']);p.add_argument('--repo-root',required=True);p.add_argument('--cache-dir',required=True);p.add_argument('--arm',choices=SPEC['arms']);p.add_argument('--output');p.add_argument('--max-turns',type=int,default=30);args=p.parse_args()
    if args.mode=='chat': require(args.arm is not None and 1<=args.max_turns<=30,'Chat needs --arm and 1–30 turns')
    else: require(args.arm is None,'Preflight and paired suite check both arms')
    if args.mode!='preflight': require(args.output,'Output directory required')
    identity=preflight(args.repo_root,args.cache_dir,args.mode!='chat' or args.arm=='ADAPTED');system,cases=static_inputs()
    identity['tokenizer_preflight']=tokenizer_preflight(identity,system)
    if args.mode=='preflight': print(json.dumps(identity,indent=2));return
    out=Path(args.output);out.mkdir(parents=True,exist_ok=False);write(out/'run_metadata.json',dict(identity,mode=args.mode,started_utc=utc()))
    rows=[];arm_meta={}
    try:
        with (out/'turns.jsonl').open('x',encoding='utf-8') as log:
            for arm in (SPEC['arms'] if args.mode=='suite' else [args.arm]):
                backend=Backend(identity,arm,system)
                try:
                    arm_meta[arm]={'versions':backend.versions,'probes':backend.probes,'generation_config':backend.generation_config,'generation_overrides':backend.decode_args,'template_sha256':digest(backend.tokenizer.chat_template)}
                    if args.mode=='suite' and arm=='ADAPTED':
                        prev=arm_meta['BASE'];cur=arm_meta[arm]
                        require(all(prev[k]==cur[k] for k in ('generation_config','generation_overrides','template_sha256')) and all(prev['versions'][k]==cur['versions'][k] for k in prev['versions']),'Paired backend configuration drift')
                    write(out/f'{arm}_backend.json',arm_meta[arm]);print(arm,'MODEL_READY',backend.probes,flush=True)
                    if args.mode=='chat':
                        h=[]
                        for i in range(1,args.max_turns+1):
                            try:u=input('You > ')
                            except EOFError:break
                            if u.strip()=='/quit':break
                            if not u.strip(): print('Empty input; session stopped.');break
                            h,r=execute_turn(backend,system,h,u,arm,'manual',i,log);rows.append(r);print('\nAvatar > '+r['assistant'],flush=True)
                    else:
                        for case in cases:
                            h=[]
                            for i,u in enumerate(case['turns'],1):
                                h,r=execute_turn(backend,system,h,u,arm,case['id'],i,log);rows.append(r);print(arm,case['id'],i,r['status'],flush=True)
                finally: backend.close()
        if identity['adapter'] is not None:verify_adapter(identity['adapter'])
        if args.mode=='suite':
            disk=[json.loads(line) for line in (out/'turns.jsonl').read_text().splitlines()];require(disk==rows,'Persisted log mismatch');stats=audit(disk,cases,system);review_export(out,disk,cases);status='FOUNDATION_SUITE_COMPLETE_REVIEW_PENDING'
        else:stats={'turns':len(rows),'limit_hits':sum(r['status']=='LIMIT' for r in rows)};status='FOUNDATION_CHAT_RECORDED'
        write(out/'result.json',{'status':status,'stats':stats,'finished_utc':utc(),'files':{p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file()},'semantic_approval':False});print(status,flush=True)
    except BaseException as exc:
        write(out/'failure.json',{'status':'INCOMPLETE','type':type(exc).__name__,'message':str(exc),'successful_turns_before_failure':len(rows),'time':utc()});raise

if __name__=='__main__':main()
