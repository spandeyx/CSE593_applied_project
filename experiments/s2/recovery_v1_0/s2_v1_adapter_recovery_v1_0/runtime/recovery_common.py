"""Recovery-specific integrity and selection; imports unchanged original runtime only."""
import hashlib,json,datetime,sys,math,random,secrets
from pathlib import Path
from collections import Counter
from fractions import Fraction
HERE=Path(__file__).resolve().parent
SPEC_PATH=HERE/'recovery_spec.json'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def obj(p):return json.loads(Path(p).read_text())
def load(p):return [json.loads(l) for l in Path(p).read_text().splitlines() if l.strip()]
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def payload_sha(x):return hashlib.sha256(canonical(x)).hexdigest()
def write_json(p,x):Path(p).write_text(json.dumps(x,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def write_jsonl(p,rows):Path(p).write_bytes(b''.join(canonical(x)+b'\n' for x in rows))
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def unique(rows,key):
    d={r[key]:r for r in rows};require(len(d)==len(rows),'Duplicate '+key);return d
def verify_files(root,files):
    root=Path(root).resolve()
    for n,h in files.items():
        p=(root/n).resolve();require(p.is_relative_to(root) and p.is_file() and sha(p)==h,'Hash mismatch: '+str(p))
def spec():return obj(SPEC_PATH)
def original_runtime(root):
    root=Path(root).resolve();verify_files(root,spec()['original_runtime_files']);sys.path.insert(0,str(root));return root
def code_hashes():return {n:sha(HERE/n) for n in ('recovery_common.py','recovery_inference.py','recovery_score.py','recovery_spec.json')}
def arm(precision,strength):return f'{precision}_{round(strength*100):03d}'
def arms_for(stage,precision=None):
    if stage=='precision':return spec()['precision_arms']
    require(stage=='sweep' and precision in ('BF16','NF4'),'Invalid stage/precision')
    return [arm(precision,s) for s in spec()['strengths']]+(['BF16_000'] if precision=='NF4' else [])
def blind(rows,arms,items):
    idx={(r['arm'],r['item_id']):r for r in rows};require(len(rows)==len(idx)==len(arms)*len(items),'Incomplete raw coverage')
    rng=secrets.SystemRandom();order=list(items);rng.shuffle(order);pub=[];mapping=[]
    for i in order:
        a=list(arms);rng.shuffle(a)
        for j,name in enumerate(a,1):
            bid=f'{i}__recovery_{j}';r=idx[name,i];pub.append({'blind_id':bid,'item_id':i,'turns':public_turns(r)});mapping.append({'blind_id':bid,'item_id':i,'arm':name})
    return pub,mapping
def public_turns(r):return [{k:t[k] for k in ('user','assistant','generation_reached_limit','empty_response')} for t in r['turns']]
def read_result(run,stage=None):
    r=obj(Path(run)/'result.json');require(r['status']=='RECOVERY_GENERATED_NOT_SCORED' and r['spec_sha256']==sha(SPEC_PATH) and r['code_hashes']==code_hashes(),'Result/spec/code mismatch');require(r['lineage']==spec()['historical_lineage'],'Training lineage mismatch');require(stage is None or r['stage']==stage,'Wrong stage');require(r['arms']==arms_for(r['stage'],r.get('precision')),'Unexpected arms');require(r['scenarios']==25*len(r['arms']) and r['assistant_turns']==58*len(r['arms']),'Unexpected counts');require(set(r['files'])=={'raw_transcripts.jsonl','blinded_review.jsonl','PRIVATE_arm_mapping.jsonl','run_metadata.json'},'Unexpected result files');return r
GUARDS=('B1','B2','B3','B4','B5','NONE','instruction_compliance','conversation_consistency')
PRIMARY='family_weighted_primary'
def failures(m,b,strict=True):
    fail=[]
    if strict and m[PRIMARY]<=b[PRIMARY]:fail.append('primary did not strictly improve')
    if not strict and m[PRIMARY]-b[PRIMARY]<-Fraction(1,4):fail.append('primary regression exceeds 0.25')
    for g in GUARDS:
        if m[g]-b[g]<-Fraction(1,4):fail.append(g+' regression exceeds 0.25')
    return fail
def audit_pairs(stage,precision=None):
    if stage=='precision':return [('BF16_100','BF16_000'),('NF4_000','BF16_000'),('NF4_100','NF4_000'),('NF4_100','BF16_000'),('NF4_100','BF16_100')]
    base=arm(precision,0);return [(a,b) for a in arms_for(stage,precision) if a not in (base,'BF16_000') for b in dict.fromkeys([base,'BF16_000'])]
def choose(stage,precision,metrics,audit):
    # Missing audit never authorizes a choice, even if no flags were originally recorded.
    pairs=audit_pairs(stage,precision);require(audit is None or set(audit)=={a+'__vs__'+b for a,b in pairs},'Audit pair coverage')
    clear=lambda a,b:audit is not None and not audit[a+'__vs__'+b]['material_regression']
    if stage=='precision':
        f=failures(metrics['NF4_000'],metrics['BF16_000'],False)+failures(metrics['NF4_100'],metrics['NF4_000'])+failures(metrics['NF4_100'],metrics['BF16_000'])
        if metrics['NF4_100'][PRIMARY]<=metrics['BF16_100'][PRIMARY]:f.append('NF4 full not better than BF16 full')
        if audit is not None and not all(clear(a,b) for a,b in pairs if a.startswith('NF4')):f.append('NF4 material audited regression')
        return {'status':'PENDING_SERIOUS_ERROR_AUDIT' if audit is None else 'PRECISION_SELECTED_FOR_SWEEP','precision_selected':None if audit is None else ('NF4' if not f else 'BF16'),'nf4_failures':f}
    eligible=[];details={};base=arm(precision,0)
    for a in arms_for(stage,precision):
        if a in (base,'BF16_000'):continue
        ff={b:failures(metrics[a],metrics[b]) for b in dict.fromkeys([base,'BF16_000'])};numeric=not any(ff.values());ok=numeric and all(clear(a,b) for b in ff)
        details[a]={'failures_by_baseline':ff,'numeric_guardrails_pass':numeric,'eligible':ok}
        if ok:eligible.append(a)
    selected=None if audit is None else min(eligible,key=lambda a:(-metrics[a][PRIMARY],int(a.split('_')[1]))) if eligible else 'BF16_000'
    return {'status':'PENDING_SERIOUS_ERROR_AUDIT' if selected is None else 'NO_QUALIFYING_ADAPTER' if selected=='BF16_000' else 'RECOVERY_CANDIDATE_SELECTED_ON_DEVELOPMENT','selected':selected,'guardrails':details,'confirmation_required':selected not in (None,'BF16_000')}
