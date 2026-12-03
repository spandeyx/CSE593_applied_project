"""Versioned, dependency-free integrity helpers. No private evaluator input."""
import hashlib,json,datetime,unicodedata,re
from pathlib import Path
APPROVED_MANIFEST='84178556580b5abacfaa1d64cc4bc8f79cefe3c435fbd198f536d10c22e2c3f4'
BEHAVIORS=('B1','B2','B3','B4','B5','NONE')
def require(ok,msg):
    if not ok: raise RuntimeError(msg)
def digest(b): return hashlib.sha256(b).hexdigest()
def sha(p): return digest(Path(p).read_bytes())
def canonical(x): return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def payload_sha(x):return digest(canonical(x))
def obj(p):return json.loads(Path(p).read_text(encoding='utf-8'))
def load(p):return [json.loads(l) for l in Path(p).read_text(encoding='utf-8').splitlines() if l.strip()]
def write_json(p,x):Path(p).write_text(json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def write_jsonl(p,x):Path(p).write_bytes(b''.join(canonical(y)+b'\n' for y in x))
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def unique(rows,key='candidate_id'):
    d={r[key]:r for r in rows};require(len(d)==len(rows),'Duplicate '+key);return d
def norm(t):return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',t).casefold().replace('’',"'")))
def check_files(folder,files):
    folder=Path(folder).resolve()
    for n,h in files.items():
        p=(folder/n).resolve();require(p.is_relative_to(folder) and p.is_file() and sha(p)==h,'File hash mismatch: '+n)
def verify_frozen(folder):
    f=Path(folder);m=obj(f/'freeze_manifest.json');require(m['status']=='FROZEN_PROJECT_OWNER_APPROVED_INTERMEDIATE_S2_V1' and m['eligible_manifest_sha256']==APPROVED_MANIFEST,'Wrong approval/freeze')
    require(set(m['files'])=={'eligible_manifest.jsonl','owner_approval.json','train.jsonl','development.jsonl','development_prompts.jsonl','config.json','matched_no_rag_prompt.txt','public_manifest_v1.json','public_training_exclusions_v1.json'},'Unexpected freeze files')
    check_files(f,m['files']);require(set(m['implementation_hashes'])=={'common.py','train_qlora.py','development_inference.py','local_snapshot_v0_5_1.py'},'Runtime implementation manifest mismatch');check_files(Path(__file__).resolve().parent,m['implementation_hashes']);require(sha(f/'eligible_manifest.jsonl')==APPROVED_MANIFEST,'Owner manifest mismatch')
    approval=obj(f/'owner_approval.json');require(approval['approved_manifest_sha256']==APPROVED_MANIFEST and approval['status']=='PROJECT_OWNER_APPROVED' and approval['counts']=={'train':153,'development':25},'Owner approval mismatch')
    original=unique(load(f/'eligible_manifest.jsonl'));t=load(f/'train.jsonl');d=load(f/'development.jsonl');seen=set();families={};system=(f/'matched_no_rag_prompt.txt').read_text().strip()
    require(len(t)==153 and len(d)==25 and len(original)==178,'Wrong frozen counts')
    for split,rows in [('train',t),('development',d)]:
        for x in rows:
            i=x['example_id'];require(i in original and i not in seen,'Invalid example ID');seen.add(i);a=original[i]
            require(x['split']==split and a['split_provisional']==split+'_candidate' and x['candidate_sha256']==a['candidate_sha256'] and x['primary_behavior']==a['primary_behavior'],'Manifest alignment error')
            msg=x['messages'];require(len(msg) in (3,5,7,9) and msg[0]=={'role':'system','content':system},'System/turn count mismatch')
            require(all(v['role']==('user' if j%2 else 'assistant') and isinstance(v['content'],str) and v['content'].strip() for j,v in enumerate(msg[1:],1)),'Invalid dialogue')
            require(x['supervised_assistant_turns']==list(range(1,(len(msg)-1)//2+1)), 'Selective masking not enabled in this release')
            for fam in x['family_ids']:require(families.setdefault(fam,split)==split,'Family crosses split')
    prompts=load(f/'development_prompts.jsonl');require(prompts==[{'item_id':x['example_id'],'user_turns':[v['content'] for v in x['messages'] if v['role']=='user']} for x in d],'Development prompts mismatch')
    c=obj(f/'config.json');require(c['dataset_manifest_sha256']==APPROVED_MANIFEST and c['status']=='OWNER_APPROVED' and c['epochs']==2 and c['learning_rate']==3e-5 and c['evaluation_retrieval'] is False,'Unexpected configuration')
    require(obj(f/'public_manifest_v1.json')['status']=='APPROVED_AND_FROZEN','Private benchmark public commitment not frozen')
    return t,d,m
