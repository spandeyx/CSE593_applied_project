#!/usr/bin/env python3
"""Offline regression tests; fake tokenizer and synthetic scores, never model results."""
import sys,tempfile,unittest,shutil,contextlib,io
from pathlib import Path
ROOT=Path(__file__).resolve().parent;sys.path[:0]=[str(ROOT/'runtime'),str(ROOT/'local_review')]
from common import *
from train_qlora import encode,tokenize_all
from development_inference import blind,ARMS
from score_and_select import check_keys,validate_scores,freeze_scores,select,decision,components
FROZEN=ROOT/'runtime/frozen';KEYS=ROOT/'local_review/development_keys.jsonl'
class FakeTokenizer:
    def apply_chat_template(self,msg,tokenize=True,add_generation_prompt=False,enable_thinking=False):
        ids=[]
        for m in msg:ids.extend([{'system':1,'user':2,'assistant':3}[m['role']],*map(lambda c:ord(c)+10,m['content']),4])
        return ids+([3] if add_generation_prompt else [])
class Tests(unittest.TestCase):
    def test_approved_freeze_and_key_coverage(self):
        t,d,m=verify_frozen(FROZEN);k=check_keys(KEYS,FROZEN);self.assertEqual(len(t),153);self.assertEqual(len(d),25);self.assertEqual(len(k),25);self.assertEqual(sum(len(x['turns']) for x in k.values()),58);self.assertEqual(len(set(components(k).values())),24)
    def test_token_mask_all_178_fake_template(self):
        t,d,_=verify_frozen(FROZEN)
        for x in t+d:
            enc=encode(FakeTokenizer(),x['messages'],100000);full=enc['input_ids'];labels=enc['labels'];expected=[]
            for m in x['messages']:
                expected.append(-100);expected.extend([ord(c)+10 for c in m['content']] if m['role']=='assistant' else [-100]*len(m['content']));expected.append(4 if m['role']=='assistant' else -100)
            self.assertEqual(labels,expected);self.assertEqual(enc['n'],sum(y!=-100 for y in expected));self.assertEqual(len(full),len(labels))
    def test_no_truncation_and_bad_template(self):
        m=[{'role':'system','content':'s'},{'role':'user','content':'u'},{'role':'assistant','content':'a'}]
        with self.assertRaises(RuntimeError):encode(FakeTokenizer(),m,5)
        class Broken(FakeTokenizer):
            def apply_chat_template(self,msg,**kw):
                v=super().apply_chat_template(msg,**kw);return v+[99] if kw.get('add_generation_prompt') else v
        with self.assertRaises(RuntimeError):encode(Broken(),m,1000)
    def test_hash_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            dst=Path(tmp)/'f';shutil.copytree(FROZEN,dst);p=dst/'train.jsonl';p.write_bytes(p.read_bytes()+b'\n');
            with self.assertRaises(RuntimeError):verify_frozen(dst)
    def fixture(self):
        k=check_keys(KEYS,FROZEN);rows=[]
        for arm in ARMS:
            for i,v in k.items():rows.append({'arm':arm,'item_id':i,'turns':[{'user':t['user'],'assistant':'SYNTHETIC TEST ONLY','generation_reached_limit':False,'empty_response':False} for t in v['turns']]})
        b,map_=blind(rows,1);return k,rows,b,map_
    def synthetic_scores(self,k,b,map_):
        m={x['blind_id']:x['arm'] for x in map_};return [{'blind_id':x['blind_id'],'item_id':x['item_id'],'transcript_sha256':payload_sha(x),'scores':{'primary':1 if m[x['blind_id']]=='S0_matched' else 2,'task_relevance':2,'instruction_compliance':2,'conversation_consistency':2 if len(x['turns'])>1 else None},'turn_notes':['Synthetic test' for t in x['turns']],'rationale':{d:'Synthetic test' for d in ('primary','task_relevance','instruction_compliance','conversation_consistency')},'serious_errors':[]} for x in b]
    def test_score_freeze_and_selection_end_to_end(self):
        k,raw,b,m=self.fixture();s=self.synthetic_scores(k,b,m)
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);r=p/'run';r.mkdir();write_jsonl(r/'raw_transcripts.jsonl',raw);write_jsonl(r/'blinded_review.jsonl',b);write_jsonl(r/'PRIVATE_arm_mapping.jsonl',m);write_json(r/'run_metadata.json',{'synthetic':True});write_json(r/'result.json',{'status':'DEVELOPMENT_GENERATED_NOT_SCORED','lineage':{'frozen_manifest_sha256':sha(FROZEN/'freeze_manifest.json'),'development_keys_sha256':sha(KEYS),'dev_nll':{'epoch-01':3.,'epoch-02':2.},'checkpoint_hashes':{'epoch-01':'fake1','epoch-02':'fake2'}},'files':{x.name:sha(x) for x in r.iterdir()}});write_jsonl(p/'scores.jsonl',s);(p/'review.md').write_text('SYNTHETIC TEST ONLY')
            # Freeze must succeed without the private map present.
            (r/'PRIVATE_arm_mapping.jsonl').rename(p/'mapping.jsonl');freeze_scores(r,KEYS,FROZEN,p/'scores.jsonl',p/'review.md',p/'frozen_scores');(p/'mapping.jsonl').rename(r/'PRIVATE_arm_mapping.jsonl')
            with contextlib.redirect_stdout(io.StringIO()):result=select(r,KEYS,FROZEN,p/'frozen_scores',p/'selection')
            self.assertEqual(result['selected'],'epoch-02');self.assertEqual(result['primary_family_components'],19)
            # Score tampering must fail before re-selection.
            (p/'frozen_scores/development_blind_scores.jsonl').write_bytes(b'')
            with self.assertRaises(RuntimeError):select(r,KEYS,FROZEN,p/'frozen_scores',p/'selection2')
    def test_reject_missing_or_invalid_score(self):
        k,_,b,m=self.fixture();s=self.synthetic_scores(k,b,m);bm={x['blind_id']:x for x in b}
        with self.assertRaises(RuntimeError):validate_scores(s[:-1],bm,k)
        s[0]['scores']['primary']=True
        with self.assertRaises(RuntimeError):validate_scores(s,bm,k)
    def test_selection_failures_and_serious_audit(self):
        k,_,b,m=self.fixture();s=self.synthetic_scores(k,b,m);mp={x['blind_id']:x['arm'] for x in m};by={a:{} for a in ARMS}
        for row in s:by[mp[row['blind_id']]][row['item_id']]=row
        nll={'epoch-01':2.,'epoch-02':2.};self.assertEqual(decision(by,k,nll)['selected'],'epoch-01')
        i=next(iter(k));by['epoch-01'][i]['serious_errors']=[{'category':'logic','turn':1,'reason':'synthetic'}];self.assertEqual(decision(by,k,nll)['status'],'PENDING_SERIOUS_ERROR_AUDIT');self.assertEqual(decision(by,k,nll,{'epoch-01':{'material_regression':True},'epoch-02':{'material_regression':False}})['selected'],'epoch-02')
        for arm in ARMS[1:]:
            for item,row in by[arm].items():row['scores']['primary']=1;row['serious_errors']=[]
        self.assertEqual(decision(by,k,nll)['selected'],'S0_matched')
    def test_individual_behavior_guardrail(self):
        k,_,b,m=self.fixture();s=self.synthetic_scores(k,b,m);mp={x['blind_id']:x['arm'] for x in m};by={a:{} for a in ARMS}
        for row in s:by[mp[row['blind_id']]][row['item_id']]=row
        for i,x in by['epoch-01'].items():
            if k[i]['primary_behavior']=='B1':x['scores']['primary']=0
        result=decision(by,k,{'epoch-01':1.,'epoch-02':2.});self.assertEqual(result['selected'],'epoch-02');self.assertTrue(any('B1 regression' in s for s in result['guardrails']['epoch-01']['failures']))
if __name__=='__main__':unittest.main(verbosity=2)
