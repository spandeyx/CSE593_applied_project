#!/usr/bin/env python3
"""Matched BF16 development comparison after the two trained arms; no additional inference sweep."""
import argparse,os,gc,time
from ability_common import *
from ability_train import inputs,plan_payload,identity,verify_preflight,verify_training

def main():
    p=argparse.ArgumentParser();p.add_argument('--original-runtime',required=True);p.add_argument('--train-dir',required=True);p.add_argument('--cache-dir',required=True);p.add_argument('--release',required=True);p.add_argument('--preflight-dir',required=True);p.add_argument('--continuation-dir',required=True);p.add_argument('--sweep-run',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    snapshot,c,lineage,tok,pres,control,dv=inputs(a.original_runtime,a.train_dir,a.cache_dir,a.release);plan=plan_payload(pres,control);expected=identity(lineage,a.release);pf=verify_preflight(a.preflight_dir,expected,plan);cont=verify_training(a.continuation_dir,expected,pf['plan_sha256'],plan['groups'],'train');root=Path(a.original_runtime);sweep=Path(a.sweep_run);sp=spec();require(sha(sweep/'result.json')==sp['sweep_result_sha256'],'Wrong original sweep result');sr=obj(sweep/'result.json');require(sr['lineage']==lineage and sr['stage']=='sweep' and sr['precision']=='BF16' and sr['status']=='RECOVERY_GENERATED_NOT_SCORED','Wrong sweep lineage');verify_files(sweep,sr['files']);oldmeta=obj(sweep/'run_metadata.json');items=load(root/'frozen/development_prompts.jsonl');system=(root/'frozen/matched_no_rag_prompt.txt').read_text().strip();from train_qlora import ids,verify_adapter
    import torch,transformers,peft,bitsandbytes
    from transformers import AutoModelForCausalLM
    from peft import PeftModel
    require(torch.cuda.is_available() and torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported(),'One BF16 CUDA GPU required');versions={'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,'bitsandbytes':bitsandbytes.__version__};require(all(versions[k]==v for k,v in oldmeta['versions'].items()) and torch.cuda.get_device_name(0)==oldmeta['gpu'],'GPU type or inference software differs from sweep')
    reuse={'BF16_000':'S0_matched','BF16_100':'epoch-02'};rows=[dict(x,arm=reuse[x['arm']]) for x in load(sweep/'raw_transcripts.jsonl') if x['arm'] in reuse];require(len(rows)==50 and len({(r['arm'],r['item_id']) for r in rows})==50 and sum(len(r['turns']) for r in rows)==116,'Endpoint coverage')
    itemmap={x['item_id']:x['user_turns'] for x in items};require(len(itemmap)==25 and sum(map(len,itemmap.values()))==58 and all([t['user'] for t in r['turns']]==itemmap[r['item_id']] for r in rows),'Endpoint user history mismatch');arms=sp['arms'];out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    continuation={'training_result_sha256':sha(Path(a.continuation_dir)/'result.json'),'release_manifest_sha256':expected['release_manifest_sha256'],'plan_sha256':pf['plan_sha256'],'steps_per_arm':cont['steps_per_arm'],'checkpoint_hashes':{k:v['adapter_hash_manifest_sha256'] for k,v in cont['arms'].items()},'supervised_tokens':{k:v['supervised_tokens'] for k,v in cont['arms'].items()},'dev_nll_diagnostic_only':{k:v['dev_nll'] for k,v in cont['arms'].items()},'sweep_result_sha256':sp['sweep_result_sha256']}
    write_json(out/'run_metadata.json',dict(expected,stage='ability',arms=arms,continuation=continuation,versions=versions,gpu=torch.cuda.get_device_name(0),generation=sp['generation'],reused_arms=list(reuse.values()),started_utc=utc()))
    kw=dict(local_files_only=True,trust_remote_code=False);dtype_kw={'dtype' if int(transformers.__version__.split('.')[0])>=5 else 'torch_dtype':torch.bfloat16};seed=c['evaluation_seed'];ck=Path(a.train_dir)/'epoch-02';new=Path(a.continuation_dir)
    def make(path=None):
        random.seed(seed);torch.manual_seed(seed);torch.cuda.manual_seed_all(seed);m=AutoModelForCausalLM.from_pretrained(str(snapshot),**kw,**dtype_kw,device_map={'':0});require(not getattr(m,'is_loaded_in_4bit',False),'Expected BF16 base')
        if path:
            m=PeftModel.from_pretrained(m,str(path),adapter_name='default',is_trainable=False,local_files_only=True)
            require(not any(v.requires_grad for v in m.parameters()),'Trainable adapter during inference')
        m.eval();return m
    probes=['What distinguishes a definition from an example?','If every triangle is a polygon, must every polygon be a triangle?','Answer with exactly one word: yes.']
    def probe(m):
        vals=[]
        for u in probes:
            inp=ids(tok,[{'role':'system','content':system},{'role':'user','content':u}],True);v=torch.tensor([inp],device='cuda')
            with torch.inference_mode():z=m(input_ids=v,attention_mask=torch.ones_like(v),use_cache=False).logits[0,-1].float().cpu()
            require(torch.isfinite(z).all().item(),'Nonfinite logits');vals.append(z)
        return vals
    def delta(x,y):return max(float((a-b).abs().max()) for a,b in zip(x,y))
    def release():gc.collect();torch.cuda.empty_cache()
    m=make();base=probe(m);del m;release();m=make(ck);parent=probe(m);del m;release();require(abs(delta(base,parent)-sr['probe_report']['BF16']['full_max_abs_delta'])<=.02,'Original full-strength probe no longer reproduces')
    report={}
    def generate(m,item,arm):
        hist=[{'role':'system','content':system}];turns=[]
        for user in item['user_turns']:
            hist.append({'role':'user','content':user});inp=ids(tok,hist,True);require(0<len(inp)<=c['evaluation_max_input_tokens'],'Input limit exceeded: no truncation');t=torch.tensor([inp],device='cuda');torch.cuda.synchronize();start=time.monotonic()
            with torch.inference_mode():g=m.generate(input_ids=t,attention_mask=torch.ones_like(t),do_sample=False,max_new_tokens=c['evaluation_max_new_tokens'],use_cache=True,pad_token_id=tok.eos_token_id)
            torch.cuda.synchronize();v=g[0,len(inp):];answer=tok.decode(v,skip_special_tokens=True).strip();turns.append({'user':user,'assistant':answer,'input_tokens':len(inp),'generated_tokens':len(v),'generation_reached_limit':len(v)>=c['evaluation_max_new_tokens'],'empty_response':not bool(answer),'elapsed_seconds':round(time.monotonic()-start,4),'prompt_token_sha256':payload_sha(inp)});hist.append({'role':'assistant','content':answer})
        return {'arm':arm,'item_id':item['item_id'],'turns':turns}
    for arm in ('persona_control','ability_recovery'):
        m=make(new/arm);v=probe(m);report[arm]={'base_max_abs_delta':delta(base,v),'parent_max_abs_delta':delta(parent,v)};require(report[arm]['base_max_abs_delta']>.02 and report[arm]['parent_max_abs_delta']>0,'New checkpoint probe did not change from base or parent');print(arm,report[arm],flush=True)
        for item in items:
            r=generate(m,item,arm);rows.append(r)
            with (out/'partial_generation.jsonl').open('ab') as f:f.write(canonical(r)+b'\n')
            print(arm,item['item_id'],'complete',flush=True)
        del m;release()
    require(len(rows)==100 and sum(len(r['turns']) for r in rows)==232,'Evaluation coverage');require(verify_adapter(ck)==lineage['checkpoint_hashes']['epoch-02'] and all(verify_adapter(new/k)==v for k,v in continuation['checkpoint_hashes'].items()),'Checkpoint files changed');pub,mapping=blind(rows,arms,itemmap);write_jsonl(out/'raw_transcripts.jsonl',rows);write_jsonl(out/'blinded_review.jsonl',pub);write_jsonl(out/'PRIVATE_arm_mapping.jsonl',mapping)
    result=dict(expected,status='ABILITY_GENERATED_NOT_SCORED',stage='ability',precision='BF16',arms=arms,continuation=continuation,scenarios=len(rows),assistant_turns=232,probe_report=report,empty_responses=sum(t['empty_response'] for r in rows for t in r['turns']),generation_limits=sum(t['generation_reached_limit'] for r in rows for t in r['turns']),files={n:sha(out/n) for n in ('raw_transcripts.jsonl','blinded_review.jsonl','PRIVATE_arm_mapping.jsonl','run_metadata.json')},finished_utc=utc());write_json(out/'result.json',result);read_result(out);print('ABILITY_GENERATED_NOT_SCORED')
if __name__=='__main__':main()
