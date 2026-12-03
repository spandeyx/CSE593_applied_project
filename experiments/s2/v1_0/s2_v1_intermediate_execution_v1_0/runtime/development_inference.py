#!/usr/bin/env python3
"""Matched BF16 S0 and both fresh adapter epochs; deterministic, no retrieval or reference answers in generation."""
import argparse, gc, math, os, random, time
from pathlib import Path
from common import *
from train_qlora import code_hashes,verify_adapter,ids
from local_snapshot_v0_5_1 import local_snapshot
ARMS=('S0_matched','epoch-01','epoch-02')

def verify_run(frozen,run,cache):
    _,_,m=verify_frozen(frozen);f=Path(frozen);r=Path(run);c=obj(f/'config.json');meta=obj(r/'run_metadata.json');res=obj(r/'result.json');snapshot=local_snapshot(cache,c)
    require(res['status']=='TRAIN_COMPLETE' and res['parameter_updated'] is True and res['steps']==78,'Training did not complete');require(meta['mode']=='train' and meta['config']==c and meta['config_sha256']==sha(f/'config.json') and meta['code_hashes']==code_hashes() and meta['frozen_manifest_sha256']==sha(f/'freeze_manifest.json'),'Training lineage mismatch');require(Path(meta['local_snapshot']).resolve()==snapshot.resolve(),'Pinned snapshot path mismatch')
    checkpoints=res['checkpoints'];require([x['name'] for x in checkpoints]==list(ARMS[1:]) and [x['epoch'] for x in checkpoints]==[1,2],'Both epoch checkpoints required')
    metrics=load(r/'metrics.jsonl');updates=[x for x in metrics if x['stage']=='update'];require([x['step'] for x in updates]==list(range(1,79)),'Update history mismatch');epochs=[x for x in metrics if x['stage']=='epoch'];require([x['epoch'] for x in epochs]==[1,2],'Epoch history mismatch')
    for x,e in zip(checkpoints,epochs):
        require(math.isfinite(x['dev_loss']) and x['dev_loss']==e['dev_loss'] and verify_adapter(r/x['name'])==x['adapter_hash_manifest_sha256'],'Invalid checkpoint digest/loss');ac=obj(r/x['name']/'adapter_config.json');require(ac['r']==c['lora_r'] and ac['lora_alpha']==c['lora_alpha'] and set(ac['target_modules'])==set(c['target_modules']),'Adapter configuration mismatch')
    lineage={'frozen_manifest_sha256':sha(f/'freeze_manifest.json'),'config_sha256':sha(f/'config.json'),'training_result_sha256':sha(r/'result.json'),'training_metadata_sha256':sha(r/'run_metadata.json'),'training_metrics_sha256':sha(r/'metrics.jsonl'),'checkpoint_hashes':{x['name']:x['adapter_hash_manifest_sha256'] for x in checkpoints},'dev_nll':{x['name']:x['dev_loss'] for x in checkpoints},'development_keys_sha256':m['development_keys_sha256'],'inference_code_sha256':sha(__file__),'snapshot':str(snapshot)}
    return snapshot,c,lineage

def blind(rows,seed):
    rng=random.Random(seed);public=[];mapping=[];items=sorted(set(r['item_id'] for r in rows));rng.shuffle(items)
    for i in items:
        group=[r for r in rows if r['item_id']==i];require(set(r['arm'] for r in group)==set(ARMS) and len(group)==3,'Incomplete arms');rng.shuffle(group)
        for j,r in enumerate(group,1):
            bid=f'{i}__response_{j}';public.append({'blind_id':bid,'item_id':i,'turns':[{k:t[k] for k in ('user','assistant','generation_reached_limit','empty_response')} for t in r['turns']]});mapping.append({'blind_id':bid,'item_id':i,'arm':r['arm']})
    return public,mapping

def main():
    p=argparse.ArgumentParser();p.add_argument('--frozen-dir',required=True);p.add_argument('--train-dir',required=True);p.add_argument('--cache-dir',required=True);p.add_argument('--output',required=True);a=p.parse_args();snapshot,c,lineage=verify_run(a.frozen_dir,a.train_dir,a.cache_dir);f=Path(a.frozen_dir);r=Path(a.train_dir);items=load(f/'development_prompts.jsonl');require(len(items)==25 and sum(len(x['user_turns']) for x in items)==58,'Unexpected dev counts');system=(f/'matched_no_rag_prompt.txt').read_text().strip()
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    import torch,transformers,peft
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import PeftModel
    require(torch.cuda.is_available() and torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported(),'One BF16 CUDA GPU required');seed=c['evaluation_seed'];torch.manual_seed(seed);torch.cuda.manual_seed_all(seed);random.seed(seed)
    kw=dict(local_files_only=True,trust_remote_code=False);tok=AutoTokenizer.from_pretrained(str(snapshot),**kw);dtype_kw={'dtype' if int(transformers.__version__.split('.')[0])>=5 else 'torch_dtype':torch.bfloat16}
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False);write_json(out/'run_metadata.json',{'lineage':lineage,'arms':ARMS,'seed':seed,'dtype':'BF16','quantization':None,'retrieval':False,'do_sample':False,'max_input_tokens':c['evaluation_max_input_tokens'],'max_new_tokens':c['evaluation_max_new_tokens'],'versions':{'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__},'gpu':torch.cuda.get_device_name(0),'started_utc':utc()})
    def probe(m):
        inp=ids(tok,[{'role':'system','content':system},{'role':'user','content':'What distinguishes a definition from an example?'}],True);t=torch.tensor([inp],device='cuda');
        with torch.inference_mode():v=m(input_ids=t,attention_mask=torch.ones_like(t),use_cache=False).logits[0,-1].float().cpu()
        require(torch.isfinite(v).all().item(),'Nonfinite probe logits');return v
    rows=[];deltas={};base_probe=None
    for arm in ARMS:
        # Independently reload base for each arm: no adapter stacking or merging.
        torch.manual_seed(seed);torch.cuda.manual_seed_all(seed);model=AutoModelForCausalLM.from_pretrained(str(snapshot),**kw,**dtype_kw,device_map={'':0});model.eval()
        if arm!='S0_matched':model=PeftModel.from_pretrained(model,str(r/arm),is_trainable=False,local_files_only=True);model.eval()
        v=probe(model)
        if arm=='S0_matched':base_probe=v
        else:
            delta=float((v-base_probe).abs().max().item());require(math.isfinite(delta) and delta>0,'Adapter reload has no effect');deltas[arm]=delta
        for item in items:
            hist=[{'role':'system','content':system}];turns=[]
            for user in item['user_turns']:
                hist.append({'role':'user','content':user});inp=ids(tok,hist,True);require(0<len(inp)<=c['evaluation_max_input_tokens'],'Input limit exceeded; refusing to drop history');t=torch.tensor([inp],device='cuda');torch.cuda.synchronize();start=time.monotonic()
                with torch.inference_mode():generated=model.generate(input_ids=t,attention_mask=torch.ones_like(t),do_sample=False,max_new_tokens=c['evaluation_max_new_tokens'],use_cache=True,pad_token_id=tok.eos_token_id)
                torch.cuda.synchronize();new=generated[0,len(inp):];answer=tok.decode(new,skip_special_tokens=True).strip();turns.append({'user':user,'assistant':answer,'input_tokens':len(inp),'generated_tokens':len(new),'generation_reached_limit':len(new)>=c['evaluation_max_new_tokens'],'empty_response':not bool(answer),'elapsed_seconds':round(time.monotonic()-start,4),'prompt_token_sha256':payload_sha(inp)});hist.append({'role':'assistant','content':answer});del generated,new,t
            row={'arm':arm,'item_id':item['item_id'],'turns':turns};rows.append(row)
            with (out/'raw_transcripts.jsonl').open('ab') as stream:stream.write(canonical(row)+b'\n')
            print(arm,item['item_id'],'complete',flush=True)
        del model;gc.collect();torch.cuda.empty_cache()
    require(len(rows)==75 and sum(len(x['turns']) for x in rows)==174,'Incomplete generation');pub,mapping=blind(rows,seed+1);write_jsonl(out/'blinded_review.jsonl',pub);write_jsonl(out/'PRIVATE_arm_mapping.jsonl',mapping)
    write_json(out/'result.json',{'status':'DEVELOPMENT_GENERATED_NOT_SCORED','lineage':lineage,'scenarios':75,'assistant_turns':174,'probe_logit_deltas':deltas,'empty_responses':sum(t['empty_response'] for x in rows for t in x['turns']),'generation_limits':sum(t['generation_reached_limit'] for x in rows for t in x['turns']),'files':{n:sha(out/n) for n in ('raw_transcripts.jsonl','blinded_review.jsonl','PRIVATE_arm_mapping.jsonl','run_metadata.json')},'finished_utc':utc()});print('DEVELOPMENT_GENERATED_NOT_SCORED',flush=True)
if __name__=='__main__':main()
