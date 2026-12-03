"""Dependency-free integrity and scheduling utilities for the new continuation branch."""
import json,hashlib,datetime,sys,random,secrets,math,re,unicodedata
from pathlib import Path
from collections import Counter
from fractions import Fraction
HERE=Path(__file__).resolve().parent
SPEC_PATH=HERE/'ability_spec.json'
FILES=('ability_common.py','ability_train.py','ability_eval.py','ability_score.py','ability_spec.json')
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(x): return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')
def payload_sha(x): return hashlib.sha256(canonical(x)).hexdigest()
def obj(p): return json.loads(Path(p).read_text(encoding='utf-8'))
def load(p): return [json.loads(x) for x in Path(p).read_text(encoding='utf-8').splitlines() if x.strip()]
def write_json(p,x): Path(p).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def write_jsonl(p,x): Path(p).write_bytes(b''.join(canonical(y)+b'\n' for y in x))
def utc(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def spec(): return obj(SPEC_PATH)
def code_hashes(): return {n:sha(HERE/n) for n in FILES}
def unique(rows,key):
    d={r[key]:r for r in rows};require(len(d)==len(rows),'Duplicate '+key);return d
def verify_files(root,files):
    root=Path(root).resolve()
    for n,h in files.items():
        p=(root/n).resolve();require(p.is_relative_to(root) and p.is_file() and sha(p)==h,'Hash mismatch: '+str(p))
def original_runtime(root):
    root=Path(root).resolve();verify_files(root,spec()['original_runtime_files']);sys.path.insert(0,str(root));require(sha(root/'frozen/freeze_manifest.json')==spec()['historical_lineage']['frozen_manifest_sha256'],'Wrong original frozen dataset');return root
def category(x): return x['generation_specification'].split('; ')[1]
def candidate_check(x):
    require(set(x)=={'candidate_id','kind','origin','example_type','source_basis','source_refs','context_texts','context_usage','ancestor_ids','family_ids','split_provisional','primary_behavior','generation_specification','source_to_target_reasoning','user_turns','assistant_targets'},'Candidate schema')
    require(re.fullmatch(r's2v1ap_\d{3}_r0',x['candidate_id']) and x['kind']=='SFT' and x['split_provisional']=='train_candidate' and x['source_basis']=='SELF_CONTAINED' and not x['source_refs'] and not x['context_texts'] and not x['ancestor_ids'],'Candidate scope')
    require(category(x) in ('deduction','compatibility','quantification','counterexample','numerical','revision','instruction','retention'),'Unknown category')
    require(len(x['family_ids'])==1 and x['family_ids'][0].startswith('ap_v1_') and 1<=len(x['user_turns'])==len(x['assistant_targets'])<=4 and all(isinstance(v,str) and v.strip() for v in x['user_turns']+x['assistant_targets']),'Candidate dialogue')
    require(x['primary_behavior'] in ('B1','B2','B3','B4','B5','NONE'),'Invalid behavior')
def messages(x,system):
    candidate_check(x);return [{'role':'system','content':system}]+[m for u,a in zip(x['user_turns'],x['assistant_targets']) for m in ({'role':'user','content':u},{'role':'assistant','content':a})]
def counts_ok(rows):
    c=Counter(category(x) for x in rows);t=spec()['training'];reason=sum(c[k] for k in ('deduction','compatibility','quantification','counterexample','numerical','revision'));inst=c['instruction']+c['retention']
    require(len(rows)>=t['min_selected'] and reason>=t['min_reasoning'] and inst>=t['min_instruction'] and all(c[k]>=t['min_per_reasoning_category'] for k in ('deduction','compatibility','quantification','counterexample','numerical','revision')) and c['instruction']>=5 and c['retention']>=5,'Insufficient cleared coverage; stop, no automatic replacements')
    return dict(c)
def verify_release(folder):
    f=Path(folder);m=obj(f/'manifest.json');require(m['training']==spec()['training'] and m['approval_method']=='Explicit owner terminal confirmation' and m['approved_utc'] and m['private_final_benchmark_used'] is False,'Release approval metadata');require(m['status']=='OWNER_APPROVED_ABILITY_RELEASE' and m['spec_sha256']==sha(SPEC_PATH) and m['code_hashes']==code_hashes() and m['candidate_file_sha256']==spec()['candidate_sha256'],'Release not approved/bound to this package');require(set(m['files'])=={'selected_candidates.jsonl','decision_ledger.jsonl'},'Release file inventory');verify_files(f,m['files'])
    rs=load(f/'selected_candidates.jsonl');led=unique(load(f/'decision_ledger.jsonl'),'candidate_id');require(len(led)==50 and set(led)=={f's2v1ap_{i:03d}_r0' for i in range(1,51)},'Ledger coverage');require(all(x['semantic_status'] in ('PASS','HOLD','BLOCK') and x['private_status'] in ('PASS','HOLD','BLOCK') for x in led.values()),'Ledger status');ids=unique(rs,'candidate_id');require(set(ids)=={i for i,x in led.items() if x['semantic_status']==x['private_status']=='PASS'},'Selection not exact dual-pass intersection')
    for x in rs:candidate_check(x);require(payload_sha(x)==led[x['candidate_id']]['candidate_sha256'],'Selected payload changed')
    require(len({x['family_ids'][0] for x in rs})==len(rs),'Family collision');require(counts_ok(rs)==m['category_counts'] and len(rs)==m['selected_count'],'Release counts');require(m['sweep_result_sha256']==spec()['sweep_result_sha256'] and m['sweep_audit_sha256']==spec()['sweep_audit_sha256'],'Sweep lineage');return rs,m

def plan_groups(preservation,control,seed=None):
    """preservation/control maps ID -> {n, category/primary_behavior}. Exact whole examples; match per update and total."""
    t=spec()['training'];rng=random.Random(t['seed'] if seed is None else seed)
    require(all(type(x['n']) is int and x['n']>0 for x in list(preservation.values())+list(control.values())),'Invalid supervised lengths')
    n=len(preservation);steps=math.ceil(n/t['max_group_size']);sizes=[n//steps+(i<n%steps) for i in range(steps)]
    # spread short instruction records across updates; serpentine distribute by length to prevent impossible all-short/long groups.
    order=sorted(preservation,key=lambda k:(-preservation[k]['n'],k));groups=[[] for _ in sizes]
    for k in order:
        choices=[i for i in range(steps) if len(groups[i])<sizes[i]]
        j=min(choices,key=lambda i:(sum(preservation[x]['n'] for x in groups[i]),len(groups[i]),i));groups[j].append(k)
    # Solve exact/near-exact k-sum using dynamic programming with bounded sums, without replacement across updates.
    # Try deterministic shuffle orders; choose plan with lowest global absolute token difference.
    best=None
    for attempt in range(24):
        avail=sorted(control);rng.shuffle(avail);pairs=[];net=0
        ix=list(range(steps));rng.shuffle(ix);ix.sort(key=lambda j:-sum(preservation[k]['n'] for k in groups[j]))
        for j in ix:
            g=groups[j];target=sum(preservation[k]['n'] for k in g);size=t['max_group_size'];tol=max(0,math.floor(target*t['max_group_token_relative_difference']+1e-10));upper=target+tol
            dp=[{} for _ in range(size+1)];dp[0][0]=()
            for k in avail:
                ln=control[k]['n']
                for q in range(size,0,-1):
                    for s,path in list(dp[q-1].items()):
                        u=s+ln
                        if u<=upper and u not in dp[q]:dp[q][u]=path+(k,)
            feasible=[(q,s) for q in range(1,size+1) for s in dp[q] if abs(s-target)<=tol]
            if not feasible:break
            q,total=min(feasible,key=lambda v:(abs(net+v[1]-target),abs(v[1]-target),v[0],v[1]));picked=dp[q][total];net+=total-target;avail=[k for k in avail if k not in picked]
            pairs.append({'group':j+1,'ability_recovery':g,'persona_control':list(picked),'recovery_tokens':target,'control_tokens':total})
        if len(pairs)!=steps:continue
        total=sum(p['recovery_tokens'] for p in pairs);diff=abs(net)/total
        if best is None or diff<best[0]:best=(diff,pairs)
        if net==0:break
    require(best is not None and best[0]<=t['max_total_token_relative_difference'],'Cannot match whole-dialogue token budgets; stop and inspect, do not truncate')
    # fixed randomized update order, same order across arms
    pairs=best[1];rng.shuffle(pairs)
    for j,p in enumerate(pairs,1):p['group']=j
    return pairs

def validate_plan(plan,preservation,control):
    t=spec()['training'];require(plan==plan_groups(preservation,control),'Plan not deterministic match');r=[k for g in plan for k in g['ability_recovery']];c=[k for g in plan for k in g['persona_control']];require(len(r)==len(set(r))==len(preservation) and set(r)==set(preservation) and len(c)==len(set(c)),'Plan coverage')
    for g in plan:
        require(1<=len(g['ability_recovery'])<=4 and 1<=len(g['persona_control'])<=4 and g['recovery_tokens']==sum(preservation[k]['n'] for k in g['ability_recovery']) and g['control_tokens']==sum(control[k]['n'] for k in g['persona_control']) and abs(g['control_tokens']-g['recovery_tokens'])/g['recovery_tokens']<=t['max_group_token_relative_difference']+1e-12,'Per-step mismatch')
    require(abs(sum(g['control_tokens']-g['recovery_tokens'] for g in plan))/sum(g['recovery_tokens'] for g in plan)<=t['max_total_token_relative_difference']+1e-12,'Total token mismatch')

def public_turns(r): return [{k:t[k] for k in ('user','assistant','generation_reached_limit','empty_response')} for t in r['turns']]
def blind(rows,arms,items):
    idx={(r['arm'],r['item_id']):r for r in rows};require(len(idx)==len(rows)==len(arms)*len(items),'Raw coverage');rng=secrets.SystemRandom();order=list(items);rng.shuffle(order);pub=[];mapping=[]
    for i in order:
        aa=list(arms);rng.shuffle(aa)
        for j,a in enumerate(aa,1):
            bid=f'{i}__ability_{j}';pub.append({'blind_id':bid,'item_id':i,'turns':public_turns(idx[a,i])});mapping.append({'blind_id':bid,'item_id':i,'arm':a})
    return pub,mapping

def read_result(run,stage=None):
    r=obj(Path(run)/'result.json');require(r['status']=='ABILITY_GENERATED_NOT_SCORED' and r['spec_sha256']==sha(SPEC_PATH) and r['code_hashes']==code_hashes(),'Result/spec/code mismatch');require(r['lineage']==spec()['historical_lineage'] and r['stage']=='ability' and r['arms']==spec()['arms'],'Unexpected lineage or arms');require(r['scenarios']==100 and r['assistant_turns']==232 and r['precision']=='BF16','Wrong evaluation counts/precision');co=r['continuation'];require(co['sweep_result_sha256']==spec()['sweep_result_sha256'] and co['release_manifest_sha256']==r['release_manifest_sha256'] and set(co['checkpoint_hashes'])==set(co['supervised_tokens'])=={'persona_control','ability_recovery'} and 9<=co['steps_per_arm']<=13,'Invalid continuation binding');require(abs(co['supervised_tokens']['persona_control']-co['supervised_tokens']['ability_recovery'])/co['supervised_tokens']['ability_recovery']<=spec()['training']['max_total_token_relative_difference']+1e-12,'Continuation token budget mismatch');require(set(r['files'])=={'raw_transcripts.jsonl','blinded_review.jsonl','PRIVATE_arm_mapping.jsonl','run_metadata.json'},'Unexpected result files');return r

def audit_pairs(stage=None,precision=None): return [('persona_control','S0_matched'),('ability_recovery','S0_matched'),('ability_recovery','persona_control'),('ability_recovery','epoch-02'),('persona_control','epoch-02')]
PRIMARY='family_weighted_primary'
def failures(m,b):
    return (['primary did not strictly improve'] if m[PRIMARY]<=b[PRIMARY] else [])+[g+' regression exceeds 0.25' for g in spec()['selection']['guardrails'] if m[g]-b[g]<-Fraction(1,4)]
def choose(stage,precision,metrics,audit):
    require(audit is None or set(audit)=={a+'__vs__'+b for a,b in audit_pairs()},'Audit coverage');details={};eligible=[]
    for a in ('persona_control','ability_recovery'):
        f=failures(metrics[a],metrics['S0_matched']);ok=not f and audit is not None and not audit[a+'__vs__S0_matched']['material_regression'];details[a]={'failures':f,'numeric_guardrails_pass':not f,'eligible':ok}
        if ok:eligible.append(a)
    sel=None if audit is None else min(eligible,key=lambda a:(-metrics[a][PRIMARY],a!='persona_control')) if eligible else 'S0_matched'
    benefit=not failures(metrics['ability_recovery'],metrics['persona_control']) and audit is not None and not audit['ability_recovery__vs__persona_control']['material_regression']
    return {'status':'PENDING_SERIOUS_ERROR_AUDIT' if sel is None else 'NO_QUALIFYING_ADAPTER' if sel=='S0_matched' else 'ABILITY_CANDIDATE_SELECTED_ON_DEVELOPMENT','selected':sel,'guardrails':details,'recovery_specific_benefit_on_development':benefit,'confirmation_required':sel not in (None,'S0_matched')}
