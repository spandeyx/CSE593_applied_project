#!/usr/bin/env python3
"""Single-GPU offline QLoRA; intentionally no evaluator files loaded as training examples."""
import argparse, collections, hashlib, json, math, os, random, sys, time
from pathlib import Path
from common import require, sha, load, obj, write_json, verify_frozen, utc, check_files
from local_snapshot_v0_5_1 import local_snapshot
ROOT=Path(__file__).resolve().parent

def code_hashes():
    return {n:sha(ROOT/n) for n in ('train_qlora.py','common.py','local_snapshot_v0_5_1.py')}

def ids(tok,msg,gen=False):
    v=tok.apply_chat_template(msg,tokenize=True,add_generation_prompt=gen,enable_thinking=False)
    if hasattr(v,'keys'):v=v['input_ids']
    if hasattr(v,'tolist'):v=v.tolist()
    require(isinstance(v,list) and (not v or isinstance(v[0],int)),'Unexpected tokenization output')
    return v

def encode(tok,msg,limit):
    full=ids(tok,msg);require(1<len(full)<=limit,'Sequence exceeds limit; never truncate');labels=[-100]*len(full);n=0
    for i,v in enumerate(msg):
        if v['role']!='assistant':continue
        prefix=ids(tok,msg[:i],True);end=ids(tok,msg[:i+1],False)
        require(len(prefix)<len(end)<=len(full) and full[:len(prefix)]==prefix and full[:len(end)]==end,'Chat template prefix mismatch; inspect tokenizer before training')
        require(all(x==-100 for x in labels[len(prefix):len(end)]),'Overlapping assistant spans');labels[len(prefix):len(end)]=full[len(prefix):len(end)];n+=len(end)-len(prefix)
    require(n>0 and labels[0]==-100,'No assistant supervision');return {'input_ids':full,'labels':labels,'n':n}

def verify_adapter(path):
    path=Path(path);files=obj(path/'adapter_file_hashes.json');require({'adapter_config.json','adapter_model.safetensors'}<=set(files),'Adapter files missing');check_files(path,files)
    require(set(files)=={str(p.relative_to(path)) for p in path.rglob('*') if p.is_file() and p.name!='adapter_file_hashes.json'},'Unexpected checkpoint files')
    return sha(path/'adapter_file_hashes.json')

def verify_smoke(folder,frozen_dir,snapshot):
    folder=Path(folder);result=obj(folder/'result.json');meta=obj(folder/'run_metadata.json')
    require(result['status']=='SMOKE_PASS' and result['steps']==2 and result['parameter_updated'] is True,'Smoke did not pass')
    require(meta['mode']=='smoke' and meta['frozen_manifest_sha256']==sha(Path(frozen_dir)/'freeze_manifest.json') and meta['config_sha256']==sha(Path(frozen_dir)/'config.json'),'Smoke lineage mismatch')
    require(meta['code_hashes']==code_hashes() and Path(meta['local_snapshot']).resolve()==snapshot.resolve(),'Smoke code/snapshot mismatch')
    require(result['checkpoints'][0]['adapter_hash_manifest_sha256']==verify_adapter(folder/'epoch-01'),'Smoke adapter hash mismatch')

def tokenize_all(tok,t,d,c):
    tr=[encode(tok,x['messages'],c['max_seq_length']) for x in t];dv=[encode(tok,x['messages'],c['max_seq_length']) for x in d]
    return tr,dv,{'train_examples':len(tr),'dev_examples':len(dv),'train_max_tokens':max(len(x['input_ids']) for x in tr),'dev_max_tokens':max(len(x['input_ids']) for x in dv),'assistant_tokens_train':sum(x['n'] for x in tr),'assistant_tokens_dev':sum(x['n'] for x in dv)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--frozen-dir',required=True);p.add_argument('--output',required=True);p.add_argument('--cache-dir',required=True);p.add_argument('--mode',choices=['preflight','smoke','train'],required=True);p.add_argument('--smoke-dir');a=p.parse_args();t,d,m=verify_frozen(a.frozen_dir)
    c=obj(Path(a.frozen_dir)/'config.json');require(c['micro_batch_size']==1,'Only microbatch=1 implemented');snapshot=local_snapshot(a.cache_dir,c)
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    from transformers import AutoTokenizer
    kwargs=dict(local_files_only=True,trust_remote_code=False)
    tok=AutoTokenizer.from_pretrained(str(snapshot),**kwargs);tr,dv,token_stats=tokenize_all(tok,t,d,c)
    if a.mode=='preflight':
        out=Path(a.output);out.mkdir(parents=True,exist_ok=False);write_json(out/'result.json',{'status':'TOKENIZER_PREFLIGHT_PASS','frozen_manifest_sha256':sha(Path(a.frozen_dir)/'freeze_manifest.json'),'code_hashes':code_hashes(),'local_snapshot':str(snapshot),'tokenization':token_stats});print(json.dumps(token_stats),flush=True);return
    if a.mode=='train':
        require(a.smoke_dir,'Full training requires --smoke-dir');verify_smoke(a.smoke_dir,a.frozen_dir,snapshot)
    import torch, transformers, peft, bitsandbytes, accelerate
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
    from peft import LoraConfig,get_peft_model,prepare_model_for_kbit_training
    require(torch.cuda.is_available() and torch.cuda.device_count()==1,'Require exactly one visible allocated CUDA GPU');require(torch.cuda.is_bf16_supported(),'BF16 unsupported');random.seed(c['seed']);torch.manual_seed(c['seed']);torch.cuda.manual_seed_all(c['seed'])
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False);log=out/'metrics.jsonl'
    def emit(x):
        x=dict(x,time_utc=__import__('datetime').datetime.now(__import__('datetime').timezone.utc).isoformat());print(json.dumps(x),flush=True)
        with log.open('a') as f:f.write(json.dumps(x)+'\n')
    write_json(out/'run_metadata.json',{'mode':a.mode,'config':c,'frozen_manifest_sha256':sha(Path(a.frozen_dir)/'freeze_manifest.json'),'config_sha256':sha(Path(a.frozen_dir)/'config.json'),'gpu':torch.cuda.get_device_name(0),'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,'bitsandbytes':bitsandbytes.__version__,'accelerate':accelerate.__version__,'cache_dir':a.cache_dir,'local_snapshot':str(snapshot),'code_hashes':code_hashes()})
    emit(dict(token_stats,stage='tokenization'))
    bnb=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16)
    dtype_kw={'dtype' if int(transformers.__version__.split('.')[0])>=5 else 'torch_dtype':torch.bfloat16};model=AutoModelForCausalLM.from_pretrained(str(snapshot),**kwargs,**dtype_kw,quantization_config=bnb,device_map={'':0});model.config.use_cache=False
    model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=True);mods={n.split('.')[-1] for n,_ in model.named_modules()};require(set(c['target_modules'])<=mods,'LoRA module mismatch')
    model=get_peft_model(model,LoraConfig(r=c['lora_r'],lora_alpha=c['lora_alpha'],lora_dropout=c['lora_dropout'],target_modules=c['target_modules'],bias='none',task_type='CAUSAL_LM'));params=[v for v in model.parameters() if v.requires_grad];require(params and all('lora_' in k for k,v in model.named_parameters() if v.requires_grad),'Unexpected trainable parameters');emit({'stage':'model','trainable_parameters':sum(v.numel() for v in params),'total_parameters':sum(v.numel() for v in model.parameters())})
    def loss(x):
        ids_=torch.tensor([x['input_ids']],device='cuda',dtype=torch.long);labels=torch.tensor([x['labels']],device='cuda',dtype=torch.long)
        with torch.autocast('cuda',dtype=torch.bfloat16):return model(input_ids=ids_,attention_mask=torch.ones_like(ids_),labels=labels).loss
    def evaluate(items):
        model.eval();total=0.;n=0
        with torch.no_grad():
            for x in items:
                l=float(loss(x).item());require(math.isfinite(l),'Nonfinite validation loss');total+=l*x['n'];n+=x['n']
        model.train();return total/n
    def save(path):
        model.save_pretrained(path,safe_serialization=True);tok.save_pretrained(path)
        write_json(path/'adapter_file_hashes.json',{str(p.relative_to(path)):sha(p) for p in path.rglob('*') if p.is_file()})
    optimizer=torch.optim.AdamW(params,lr=c['learning_rate'],weight_decay=c['weight_decay']);acc=c['gradient_accumulation_steps'];epochs=c['epochs'] if a.mode=='train' else 1;total_steps=math.ceil(len(tr)/acc)*epochs if a.mode=='train' else 2;warm=max(1,int(total_steps*c['warmup_fraction']));step=0;checkpoints=[]
    before=evaluate(dv if a.mode=='train' else dv[:2]);emit({'stage':'baseline_dev','loss':before,'subset':a.mode=='smoke'});probe=next(v for k,v in model.named_parameters() if 'lora_B' in k and v.requires_grad);initial=probe.detach().clone()
    for epoch in range(1,epochs+1):
        order=list(range(len(tr)));random.Random(c['seed']+epoch).shuffle(order)
        if a.mode=='smoke':order=order[:2*acc]
        for i in range(0,len(order),acc):
            group=[tr[j] for j in order[i:i+acc]];n=sum(x['n'] for x in group);optimizer.zero_grad(set_to_none=True);running=0.
            lr=c['learning_rate']*(min(1.,(step+1)/warm) if step<warm else max(.1,.5*(1+math.cos(math.pi*(step-warm)/max(1,total_steps-warm)))))
            for g in optimizer.param_groups:g['lr']=lr
            for x in group:
                l=loss(x);require(torch.isfinite(l).item(),'Nonfinite training loss');running+=float(l.detach())*x['n'];(l*x['n']/n).backward()
            gn=torch.nn.utils.clip_grad_norm_(params,c['max_grad_norm']);require(torch.isfinite(gn).item(),'Nonfinite gradient');optimizer.step();step+=1;emit({'stage':'update','epoch':epoch,'step':step,'loss':running/n,'lr':lr,'gradient_norm':float(gn),'peak_gpu_GiB':torch.cuda.max_memory_allocated()/2**30})
        val=evaluate(dv if a.mode=='train' else dv[:2]);path=out/f'epoch-{epoch:02}';save(path);emit({'stage':'epoch','epoch':epoch,'dev_loss':val,'checkpoint':str(path)})
        checkpoints.append({'epoch':epoch,'name':path.name,'dev_loss':val,'adapter_hash_manifest_sha256':verify_adapter(path)})
    require(step==total_steps and not torch.equal(probe.detach(),initial),'Step count or LoRA update failure');write_json(out/'result.json',{'status':'SMOKE_PASS' if a.mode=='smoke' else 'TRAIN_COMPLETE','steps':step,'baseline_dev_loss':before,'checkpoints':checkpoints,'selection':'PENDING_BEHAVIORAL_DEVELOPMENT_REVIEW; no adapter selected by NLL','parameter_updated':True});print('PASS',a.mode,flush=True)
if __name__=='__main__':main()
