#!/usr/bin/env python3
"""Offline, inference-only adapter recovery. Existing artifacts are read-only."""
import argparse,gc,os,time,random,math
from recovery_common import *

def set_strength(model,strength,expected):
    # PEFT standard LoRA, one active adapter; no weight merging or checkpoint writes.
    observed=set()
    for n,m in model.named_modules():
        if not hasattr(m,'lora_A') or not hasattr(m,'scaling') or 'default' not in m.lora_A:continue
        require(set(m.lora_A)==set(m.lora_B)==set(m.scaling)=={'default'},'Unexpected adapter stacking')
        require(not getattr(m,'merged',False) and not getattr(m,'disable_adapters',False),'Inactive/merged adapter')
        require(float(m.scaling['default'])==2.0,'Unexpected original LoRA scaling')
        key=n+'.lora_A.weight';require(key in expected,'Unexpected LoRA layer '+key)
        m.scaling['default']=2.0*strength
        require(m.scaling['default']==2.0*strength,'Scaling failed');observed.add(key)
    require(observed==expected and observed,'LoRA tensor/layer coverage mismatch');return len(observed)

def validate_parent(a):
    root=original_runtime(a.original_runtime)
    from development_inference import verify_run
    snapshot,c,lineage=verify_run(root/'frozen',a.train_dir,a.cache_dir)
    s=spec();require(lineage==s['historical_lineage'],'Not the exact original experiment')
    old=Path(a.historical_run);require(sha(old/'result.json')==s['historical_result_sha256'],'Original inference result mismatch');res=obj(old/'result.json');verify_files(old,res['files']);require(res['lineage']==lineage,'Historical lineage mismatch')
    return root,snapshot,c,lineage,old

def main():
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['preflight','precision','sweep']);p.add_argument('--original-runtime',required=True);p.add_argument('--train-dir',required=True);p.add_argument('--historical-run',required=True);p.add_argument('--cache-dir',required=True);p.add_argument('--output',required=True);p.add_argument('--preflight-dir');p.add_argument('--precision-run');p.add_argument('--precision-selection');a=p.parse_args()
    root,snapshot,c,lineage,old=validate_parent(a);from train_qlora import ids,verify_adapter
    if a.stage!='preflight':
        require(a.preflight_dir,'GPU preflight required');prf=obj(Path(a.preflight_dir)/'result.json');require(prf['status']=='RECOVERY_GPU_PREFLIGHT_PASS' and prf['spec_sha256']==sha(SPEC_PATH) and prf['code_hashes']==code_hashes() and prf['lineage']==lineage,'GPU preflight lineage mismatch')
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',TOKENIZERS_PARALLELISM='false')
    import torch,transformers,peft,bitsandbytes
    from transformers import AutoModelForCausalLM,AutoTokenizer,BitsAndBytesConfig
    from peft import PeftModel
    from safetensors import safe_open
    require(torch.cuda.is_available() and torch.cuda.device_count()==1 and torch.cuda.is_bf16_supported(),'One BF16 CUDA GPU required')
    oldmeta=obj(old/'run_metadata.json');versions={'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,'bitsandbytes':bitsandbytes.__version__};require(all(versions[k]==v for k,v in oldmeta['versions'].items()),'Original inference versions differ')
    require(torch.cuda.get_device_name(0)==oldmeta['gpu'],'GPU type differs from original comparison')
    items=load(root/'frozen/development_prompts.jsonl');require(len(items)==25 and sum(len(x['user_turns']) for x in items)==58,'Development count mismatch');system=(root/'frozen/matched_no_rag_prompt.txt').read_text().strip()
    ck=Path(a.train_dir)/'epoch-02';ac=obj(ck/'adapter_config.json');require(ac['r']==16 and ac['lora_alpha']==32 and ac.get('bias')=='none' and not ac.get('use_dora') and not ac.get('use_rslora') and not ac.get('rank_pattern') and not ac.get('alpha_pattern') and not ac.get('modules_to_save') and not ac.get('lora_bias'),'Unsupported adapter form')
    with safe_open(str(ck/'adapter_model.safetensors'),framework='pt',device='cpu') as f:keys=set(f.keys())
    expected={k for k in keys if k.endswith('.lora_A.weight')};require(expected and keys==expected|{k.replace('.lora_A.weight','.lora_B.weight') for k in expected},'Unexpected adapter tensors')
    require({k.split('.')[-3] for k in expected}==set(c['target_modules']),'Adapter projection coverage mismatch')
    seed=c['evaluation_seed'];kw=dict(local_files_only=True,trust_remote_code=False);tok=AutoTokenizer.from_pretrained(str(snapshot),**kw);dtype_kw={'dtype' if int(transformers.__version__.split('.')[0])>=5 else 'torch_dtype':torch.bfloat16}
    def make(precision,strength):
        torch.manual_seed(seed);torch.cuda.manual_seed_all(seed);random.seed(seed)
        q={} if precision=='BF16' else {'quantization_config':BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16)}
        m=AutoModelForCausalLM.from_pretrained(str(snapshot),**kw,**dtype_kw,**q,device_map={'':0});m.eval();require(bool(getattr(m,'is_loaded_in_4bit',False))==(precision=='NF4'),'Actual quantization mismatch')
        if precision=='NF4':
            import bitsandbytes as bnb
            quantized=[x for x in m.modules() if isinstance(x,bnb.nn.Linear4bit)];require(quantized and all(x.compute_dtype==torch.bfloat16 and x.weight.quant_type=='nf4' and x.weight.quant_state is not None and x.weight.quant_state.nested for x in quantized),'NF4/double-quant/BF16 computation not verified')
        if strength is not None:
            m=PeftModel.from_pretrained(m,str(ck),adapter_name='default',is_trainable=False,local_files_only=True);m.eval();set_strength(m,strength,expected)
        require(not any(x.requires_grad for x in m.parameters()) if strength is not None else True,'Trainable adapter during inference')
        return m
    probes=['What distinguishes a definition from an example?','If every triangle is a polygon, must every polygon be a triangle?','Answer with exactly one word: yes.']
    def probe(m):
        vv=[]
        for u in probes:
            inp=ids(tok,[{'role':'system','content':system},{'role':'user','content':u}],True);t=torch.tensor([inp],device='cuda')
            with torch.inference_mode():v=m(input_ids=t,attention_mask=torch.ones_like(t),use_cache=False).logits[0,-1].float().cpu()
            require(torch.isfinite(v).all().item(),'Nonfinite probe logits');vv.append(v)
        return vv
    def delta(a,b):return max(float((x-y).abs().max()) for x,y in zip(a,b))
    def release():gc.collect();torch.cuda.empty_cache()
    def generate(m,item,name):
        hist=[{'role':'system','content':system}];turns=[]
        for user in item['user_turns']:
            hist.append({'role':'user','content':user});inp=ids(tok,hist,True);require(0<len(inp)<=c['evaluation_max_input_tokens'],'Input limit exceeded; no truncation');t=torch.tensor([inp],device='cuda');torch.cuda.synchronize();start=time.monotonic()
            with torch.inference_mode():g=m.generate(input_ids=t,attention_mask=torch.ones_like(t),do_sample=False,max_new_tokens=c['evaluation_max_new_tokens'],use_cache=True,pad_token_id=tok.eos_token_id)
            torch.cuda.synchronize();new=g[0,len(inp):];answer=tok.decode(new,skip_special_tokens=True).strip();turns.append({'user':user,'assistant':answer,'input_tokens':len(inp),'generated_tokens':len(new),'generation_reached_limit':len(new)>=c['evaluation_max_new_tokens'],'empty_response':not bool(answer),'elapsed_seconds':round(time.monotonic()-start,4),'prompt_token_sha256':payload_sha(inp)});hist.append({'role':'assistant','content':answer})
        return {'arm':name,'item_id':item['item_id'],'turns':turns}
    historical={(r['arm'],r['item_id']):r for r in load(old/'raw_transcripts.jsonl')};precision=None;parent=None;rows=[];reused=[]
    if a.stage=='sweep':
        require(a.precision_run and a.precision_selection,'Precision result and finalized selection required');pr=read_result(a.precision_run,'precision');verify_files(a.precision_run,pr['files']);sel=obj(a.precision_selection);require(sel['status']=='PRECISION_SELECTED_FOR_SWEEP' and sel['spec_sha256']==sha(SPEC_PATH) and sel['inference_result_sha256']==sha(Path(a.precision_run)/'result.json') and sel['audit_sha256'] and sel['score_freeze_sha256'],'Selection not bound to audited precision run');precision=sel['precision_selected'];require(precision in ('BF16','NF4'),'Bad precision choice');parent={'precision_result_sha256':sha(Path(a.precision_run)/'result.json'),'precision_selection_sha256':sha(a.precision_selection)}
        reused=[arm(precision,0),arm(precision,1)]+(['BF16_000'] if precision=='NF4' else []);rows=[r for r in load(Path(a.precision_run)/'raw_transcripts.jsonl') if r['arm'] in reused]
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    stage_arms=arms_for(a.stage,precision) if a.stage!='preflight' else []
    meta={'stage':a.stage,'precision':precision,'arms':stage_arms,'lineage':lineage,'spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes(),'versions':versions,'gpu':torch.cuda.get_device_name(0),'seed':seed,'reused_arms':reused,'parent':parent,'started_utc':utc()};write_json(out/'run_metadata.json',meta)
    # Zero-strength wrapper check at each precision; full adapter delta verifies activation.
    probe_report={};base_probes={}
    for prec in (('BF16','NF4') if a.stage!='sweep' else (precision,)):
        m=make(prec,None);b=probe(m);base_probes[prec]=b;del m;release()
        m=make(prec,0);z=probe(m);zd=delta(b,z);require(zd<=0.02,'Zero-strength probe mismatch: '+str(zd));del m;release()
        m=make(prec,1);f=probe(m);fd=delta(b,f);require(fd>0.02 and math.isfinite(fd),'Full adapter has no measurable effect');del m;release()
        probe_report[prec]={'zero_max_abs_delta':zd,'full_max_abs_delta':fd,'scaled_layers':len(expected)}
        print(prec,probe_report[prec],flush=True)
    # Reproduce two original BF16 cases at each endpoint in preflight; actual precision run repeats this check on full generated records.
    def compare_old(row):
        oldrow=historical[('S0_matched' if row['arm']=='BF16_000' else 'epoch-02',row['item_id'])]
        fields=('user','assistant','input_tokens','generated_tokens','prompt_token_sha256','generation_reached_limit','empty_response')
        require([{k:t[k] for k in fields} for t in row['turns']]==[{k:t[k] for k in fields} for t in oldrow['turns']], 'Historical BF16 reproduction mismatch: '+row['arm']+' '+row['item_id'])
    if a.stage=='preflight':
        for name,strength in [('BF16_000',None),('BF16_100',1)]:
            m=make('BF16',strength)
            for item in items:
                if item['item_id'] in spec()['reproduction_items']:compare_old(generate(m,item,name))
            del m;release()
        require(verify_adapter(ck)==lineage['checkpoint_hashes']['epoch-02'],'Checkpoint changed');write_json(out/'result.json',{'status':'RECOVERY_GPU_PREFLIGHT_PASS','lineage':lineage,'spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes(),'probe_report':probe_report,'reproduced_items':spec()['reproduction_items'],'finished_utc':utc()});print('RECOVERY_GPU_PREFLIGHT_PASS',flush=True);return
    for name in stage_arms:
        if name in reused:continue
        prec,st=name.split('_');strength=int(st)/100;m=make(prec,None if strength==0 else strength);v=probe(m);d=delta(v,base_probes[prec]);require(d<=0.02 if strength==0 else d>0.02,'Adapter activation probe failed');probe_report[name]=d
        for item in items:
            row=generate(m,item,name)
            if name in ('BF16_000','BF16_100') and item['item_id'] in spec()['reproduction_items']:compare_old(row)
            rows.append(row)
            with (out/'partial_generation.jsonl').open('ab') as stream:stream.write(canonical(row)+b'\n')
            print(name,item['item_id'],'complete',flush=True)
        del m;release()
    pub,mapping=blind(rows,stage_arms,[i['item_id'] for i in items]);require(sum(len(x['turns']) for x in rows)==58*len(stage_arms),'Turn coverage');require(verify_adapter(ck)==lineage['checkpoint_hashes']['epoch-02'],'Checkpoint changed');write_jsonl(out/'raw_transcripts.jsonl',rows);write_jsonl(out/'blinded_review.jsonl',pub);write_jsonl(out/'PRIVATE_arm_mapping.jsonl',mapping)
    write_json(out/'result.json',{'status':'RECOVERY_GENERATED_NOT_SCORED','stage':a.stage,'precision':precision,'arms':stage_arms,'spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes(),'lineage':lineage,'parent':parent,'scenarios':len(rows),'assistant_turns':58*len(stage_arms),'probe_report':probe_report,'empty_responses':sum(t['empty_response'] for x in rows for t in x['turns']),'generation_limits':sum(t['generation_reached_limit'] for x in rows for t in x['turns']),'files':{n:sha(out/n) for n in ('raw_transcripts.jsonl','blinded_review.jsonl','PRIVATE_arm_mapping.jsonl','run_metadata.json')},'finished_utc':utc()});print('RECOVERY_GENERATED_NOT_SCORED',flush=True)
if __name__=='__main__':main()
