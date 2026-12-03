#!/usr/bin/env python3
"""Bounded continuation from exact epoch-02; token-matched control and recovery."""
import argparse,os,gc,time
from ability_common import *
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')

def inputs(original,train_dir,cache,release):
    root=original_runtime(original)
    from development_inference import verify_run
    from common import verify_frozen
    from train_qlora import encode
    from transformers import AutoTokenizer
    snapshot,c,lineage=verify_run(root/'frozen',train_dir,cache);require(lineage==spec()['historical_lineage'],'Exact original training lineage required')
    train,dev,_=verify_frozen(root/'frozen');selected,manifest=verify_release(release);system=(root/'frozen/matched_no_rag_prompt.txt').read_text().strip();tok=AutoTokenizer.from_pretrained(str(snapshot),local_files_only=True,trust_remote_code=False);limit=spec()['training']['max_seq_length']
    pres={x['candidate_id']:dict(encode(tok,messages(x,system),limit),category=category(x),primary_behavior=x['primary_behavior'],assistant_turns=len(x['assistant_targets'])) for x in selected};control={x['example_id']:dict(encode(tok,x['messages'],limit),primary_behavior=x['primary_behavior'],assistant_turns=len(x['supervised_assistant_turns'])) for x in train};dv=[encode(tok,x['messages'],limit) for x in dev]
    return snapshot,c,lineage,tok,pres,control,dv

def plan_payload(pres,control):
    p={i:{'n':x['n'],'category':x['category'],'primary_behavior':x['primary_behavior']} for i,x in pres.items()};c={i:{'n':x['n'],'primary_behavior':x['primary_behavior']} for i,x in control.items()};groups=plan_groups(p,c);validate_plan(groups,p,c)
    rids=[k for g in groups for k in g['ability_recovery']];cids=[k for g in groups for k in g['persona_control']];rt=sum(g['recovery_tokens'] for g in groups);ct=sum(g['control_tokens'] for g in groups)
    return {'groups':groups,'steps_per_arm':len(groups),'dialogues_per_arm':{'ability_recovery':len(rids),'persona_control':len(cids)},'recovery_supervised_tokens':rt,'control_supervised_tokens':ct,'total_relative_difference':abs(rt-ct)/rt,'max_group_relative_difference':max(abs(g['recovery_tokens']-g['control_tokens'])/g['recovery_tokens'] for g in groups),'recovery_category_tokens':{cat:sum(p[k]['n'] for k in rids if p[k]['category']==cat) for cat in sorted({x['category'] for x in p.values()})},'control_behavior_counts':dict(Counter(c[k]['primary_behavior'] for k in cids)),'total_input_tokens':{'ability_recovery':sum(len(pres[k]['input_ids']) for k in rids),'persona_control':sum(len(control[k]['input_ids']) for k in cids)},'non_supervised_input_tokens':{'ability_recovery':sum(len(pres[k]['input_ids'])-pres[k]['n'] for k in rids),'persona_control':sum(len(control[k]['input_ids'])-control[k]['n'] for k in cids)},'assistant_turns_per_arm':{'ability_recovery':sum(pres[k].get('assistant_turns',0) for k in rids),'persona_control':sum(control[k].get('assistant_turns',0) for k in cids)},'control_behavior_tokens':{b:sum(c[k]['n'] for k in cids if c[k]['primary_behavior']==b) for b in sorted({c[k]['primary_behavior'] for k in cids})},'max_sequence_tokens':{'ability_recovery':max(len(pres[k]['input_ids']) for k in rids),'persona_control':max(len(control[k]['input_ids']) for k in cids)}}

def identity(lineage,release):return {'lineage':lineage,'release_manifest_sha256':sha(Path(release)/'manifest.json'),'spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes()}
def verify_preflight(path,expected,plan):
    p=Path(path);r=obj(p/'result.json');require(r['status']=='ABILITY_TOKENIZER_PREFLIGHT_PASS' and all(r[k]==v for k,v in expected.items()) and r['plan_sha256']==sha(p/'training_plan.json') and obj(p/'training_plan.json')==plan,'Preflight/plan binding mismatch');return r

def verify_training(path,expected,plan_sha,groups,mode):
    steps=len(groups)
    from train_qlora import verify_adapter
    p=Path(path);r=obj(p/'result.json');require(r['status']==('ABILITY_SMOKE_PASS' if mode=='smoke' else 'ABILITY_TRAIN_COMPLETE') and all(r[k]==v for k,v in expected.items()) and r['plan_sha256']==plan_sha and r['steps_per_arm']==steps and r['mode']==mode,'Training result binding mismatch')
    require(set(r['arms'])=={'persona_control','ability_recovery'} and sha(p/'metrics.jsonl')==r['metrics_sha256'] and sha(p/'run_metadata.json')==r['metadata_sha256'],'Training files mismatch');rows=load(p/'metrics.jsonl')
    for a,info in r['arms'].items():
        updates=[x for x in rows if x['arm']==a and x['stage']=='update'];require([x['step'] for x in updates]==list(range(1,steps+1)) and sum(x['supervised_tokens'] for x in updates)==info['supervised_tokens'] and all(math.isfinite(x['loss']) and math.isfinite(x['gradient_norm']) for x in updates),'Update history mismatch');require(all(u['example_ids']==g[a] and u['supervised_tokens']==g['control_tokens' if a=='persona_control' else 'recovery_tokens'] and u['lr']==spec()['training']['learning_rate'] for u,g in zip(updates,groups)),'Executed update differs from frozen plan');require(info['parameter_updated'] is True and verify_adapter(p/a)==info['adapter_hash_manifest_sha256'] and math.isfinite(info['dev_nll']),'Checkpoint invalid')
    return r

def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['preflight','smoke','train']);p.add_argument('--original-runtime',required=True);p.add_argument('--train-dir',required=True);p.add_argument('--cache-dir',required=True);p.add_argument('--release',required=True);p.add_argument('--output',required=True);p.add_argument('--preflight-dir');p.add_argument('--smoke-dir');a=p.parse_args()
    snapshot,c,lineage,tok,pres,control,dv=inputs(a.original_runtime,a.train_dir,a.cache_dir,a.release);expected=identity(lineage,a.release);plan=plan_payload(pres,control);out=Path(a.output)
    if a.mode=='preflight':
        out.mkdir(parents=True,exist_ok=False);write_json(out/'training_plan.json',plan);write_json(out/'result.json',dict(expected,status='ABILITY_TOKENIZER_PREFLIGHT_PASS',plan_sha256=sha(out/'training_plan.json'),finished_utc=utc()));print(json.dumps({k:v for k,v in plan.items() if k!='groups'},indent=2));print('ABILITY_TOKENIZER_PREFLIGHT_PASS');return
    require(a.preflight_dir,'Tokenizer preflight required');pf=verify_preflight(a.preflight_dir,expected,plan);ps=pf['plan_sha256'];t=spec()['training'];groups=plan['groups'][:t['smoke_steps']] if a.mode=='smoke' else plan['groups']
    if a.mode=='train':require(a.smoke_dir,'Both-arm smoke required');verify_training(a.smoke_dir,expected,ps,plan['groups'][:t['smoke_steps']],'smoke')
    import torch,transformers,peft,bitsandbytes,accelerate
    from transformers import AutoModelForCausalLM,BitsAndBytesConfig
    from peft import PeftModel,prepare_model_for_kbit_training,get_peft_model_state_dict
    from safetensors.torch import load_file
    from train_qlora import verify_adapter
    require(torch.cuda.is_available() and torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported(),'Exactly one BF16-capable allocated CUDA GPU required')
    ck=Path(a.train_dir)/'epoch-02';parent_hash=verify_adapter(ck);require(parent_hash==lineage['checkpoint_hashes']['epoch-02'],'Wrong parent adapter');ac=obj(ck/'adapter_config.json');require(ac['r']==c['lora_r'] and ac['lora_alpha']==c['lora_alpha'] and ac['lora_dropout']==c['lora_dropout'] and set(ac['target_modules'])==set(c['target_modules']) and ac.get('bias')=='none' and not ac.get('modules_to_save') and not ac.get('use_dora') and not ac.get('use_rslora') and not ac.get('rank_pattern') and not ac.get('alpha_pattern'),'Unsupported original adapter')
    parent=load_file(str(ck/'adapter_model.safetensors'),device='cpu');require(len(parent)==504 and all(k.endswith(('.lora_A.weight','.lora_B.weight')) for k in parent),'Parent tensor inventory')
    versions={'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,'bitsandbytes':bitsandbytes.__version__,'accelerate':accelerate.__version__};oldmeta=obj(Path(a.train_dir)/'run_metadata.json');require(all(versions[k]==oldmeta[k] for k in versions),'Training package versions changed since original run')
    out.mkdir(parents=True,exist_ok=False);log=out/'metrics.jsonl';write_json(out/'run_metadata.json',dict(expected,mode=a.mode,plan_sha256=ps,training=t,versions=versions,gpu=torch.cuda.get_device_name(0),snapshot=str(snapshot),started_utc=utc(),parent_adapter_manifest_sha256=parent_hash,optimizer_state='fresh, not resumed'))
    def emit(x):
        x=dict(x,time_utc=utc());print(json.dumps(x),flush=True)
        with log.open('ab') as f:f.write(canonical(x)+b'\n')
    def run_arm(arm):
        seed=t['seed'];random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed);torch.cuda.reset_peak_memory_stats()
        kw=dict(local_files_only=True,trust_remote_code=False);dtype_kw={'dtype' if int(transformers.__version__.split('.')[0])>=5 else 'torch_dtype':torch.bfloat16}
        q=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16)
        m=AutoModelForCausalLM.from_pretrained(str(snapshot),**kw,**dtype_kw,quantization_config=q,device_map={'':0});require(bool(getattr(m,'is_loaded_in_4bit',False)),'Expected 4-bit base');ql=[x for x in m.modules() if isinstance(x,bitsandbytes.nn.Linear4bit)];require(ql and all(x.compute_dtype==torch.bfloat16 and x.weight.quant_type=='nf4' and x.weight.quant_state is not None and x.weight.quant_state.nested for x in ql),'Actual NF4/double quant/BF16 mismatch');m.config.use_cache=False
        m=prepare_model_for_kbit_training(m,use_gradient_checkpointing=True);m=PeftModel.from_pretrained(m,str(ck),adapter_name='default',is_trainable=True,local_files_only=True)
        params=[v for k,v in m.named_parameters() if v.requires_grad];require(sum(v.numel() for v in params)==t['trainable_parameters'] and all('lora_' in k for k,v in m.named_parameters() if v.requires_grad),'Wrong trainable parameter inventory');require(not any(getattr(x,'merged',False) for x in m.modules()),'Unexpected merged adapter')
        current=get_peft_model_state_dict(m,adapter_name='default');require(set(current)==set(parent) and all(torch.equal(current[k].detach().cpu(),parent[k].to(dtype=current[k].dtype)) for k in parent),'Parent adapter did not reload exactly');del current
        optimizer=torch.optim.AdamW(params,lr=t['learning_rate'],weight_decay=t['weight_decay']);data=control if arm=='persona_control' else pres
        def loss(x):
            inp=torch.tensor([x['input_ids']],device='cuda',dtype=torch.long);lab=torch.tensor([x['labels']],device='cuda',dtype=torch.long)
            with torch.autocast('cuda',dtype=torch.bfloat16):return m(input_ids=inp,attention_mask=torch.ones_like(inp),labels=lab).loss
        def eval_dev():
            m.eval();v=0.;n=0
            with torch.no_grad():
                for x in (dv[:2] if a.mode=='smoke' else dv):
                    l=float(loss(x));require(math.isfinite(l),'Nonfinite dev loss');v+=l*x['n'];n+=x['n']
            m.train();return v/n
        before=eval_dev();emit({'arm':arm,'stage':'baseline_dev','loss':before,'subset':a.mode=='smoke'});total=0;m.train()
        for j,g in enumerate(groups,1):
            ids_=g[arm];n=sum(data[k]['n'] for k in ids_);require(n==g['control_tokens' if arm=='persona_control' else 'recovery_tokens'],'Group token mismatch');optimizer.zero_grad(set_to_none=True);running=0.
            for k in ids_:
                x=data[k];l=loss(x);require(torch.isfinite(l).item(),'Nonfinite train loss');running+=float(l.detach())*x['n'];(l*x['n']/n).backward()
            gn=torch.nn.utils.clip_grad_norm_(params,t['max_grad_norm']);require(torch.isfinite(gn).item(),'Nonfinite gradient');optimizer.step();total+=n;emit({'arm':arm,'stage':'update','step':j,'example_ids':ids_,'supervised_tokens':n,'loss':running/n,'gradient_norm':float(gn),'lr':t['learning_rate'],'peak_gpu_GiB':torch.cuda.max_memory_allocated()/2**30})
        after=eval_dev();state=get_peft_model_state_dict(m,adapter_name='default');require(all(torch.isfinite(v).all().item() for v in state.values()),'Nonfinite adapter');changed=any(not torch.equal(state[k].detach().cpu(),parent[k].to(dtype=state[k].dtype)) for k in parent);del state;require(changed,'No parameter update')
        path=out/arm;m.save_pretrained(path,safe_serialization=True);tok.save_pretrained(path);write_json(path/'adapter_file_hashes.json',{str(p.relative_to(path)):sha(p) for p in path.rglob('*') if p.is_file()});h=verify_adapter(path);require(h!=parent_hash,'Unchanged adapter file manifest');emit({'arm':arm,'stage':'final_dev','loss':after,'subset':a.mode=='smoke'});return {'adapter_hash_manifest_sha256':h,'baseline_dev_nll':before,'dev_nll':after,'parameter_updated':True,'supervised_tokens':total,'peak_gpu_GiB':torch.cuda.max_memory_allocated()/2**30}
    results={}
    for arm in ('persona_control','ability_recovery'):
        results[arm]=run_arm(arm);gc.collect();torch.cuda.empty_cache()
    require(abs(results['persona_control']['baseline_dev_nll']-results['ability_recovery']['baseline_dev_nll'])<=1e-5,'Starting losses differ despite shared checkpoint');require(verify_adapter(ck)==parent_hash,'Parent modified')
    result=dict(expected,status='ABILITY_SMOKE_PASS' if a.mode=='smoke' else 'ABILITY_TRAIN_COMPLETE',mode=a.mode,plan_sha256=ps,steps_per_arm=len(groups),arms=results,metrics_sha256=sha(log),metadata_sha256=sha(out/'run_metadata.json'),selection='NONE: requires blinded behavior and audit',finished_utc=utc());write_json(out/'result.json',result);verify_training(out,expected,ps,groups,a.mode);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
