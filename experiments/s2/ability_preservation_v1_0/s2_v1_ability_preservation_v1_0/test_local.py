#!/usr/bin/env python3
"""CPU-only synthetic regression fixtures; never authorize or train actual candidates."""
import os,sys,unittest,tempfile,shutil,zipfile,json,io,contextlib,random,hashlib
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'runtime'))
from ability_common import *
from ability_train import plan_payload
import prepare_release,ability_score
ORIG=Path(os.environ.get('ORIGINAL_EXP',str(ROOT.parent/'s2_v1_intermediate_execution_v1_0'))).resolve()

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=original_runtime(ORIG/'runtime');from common import verify_frozen
        cls.train,cls.dev,_=verify_frozen(cls.original/'frozen');cls.candidates=load(ROOT/'review/candidates.jsonl')
    def test_candidates_and_packets(self):
        self.assertEqual(sha(ROOT/'review/candidates.jsonl'),spec()['candidate_sha256']);self.assertEqual(len(self.candidates),50);self.assertEqual(sum(len(x['assistant_targets']) for x in self.candidates),86)
        self.assertEqual(counts_ok(self.candidates),{'deduction':5,'compatibility':5,'quantification':5,'counterexample':5,'numerical':5,'revision':5,'instruction':10,'retention':10})
        for x in self.candidates:candidate_check(x)
        self.assertEqual(len({x['family_ids'][0] for x in self.candidates}),50)
        for name,cn in [('ability_semantic_review_50.zip','candidates.jsonl'),('ability_private_screen_50.zip','private_screen_candidates.jsonl')]:
            with zipfile.ZipFile(ROOT/'review'/name) as z:
                self.assertIsNone(z.testzip());self.assertEqual(z.read(cn),(ROOT/'review/candidates.jsonl').read_bytes())
                for l in z.read('SHA256SUMS.txt').decode().splitlines():
                    h,n=l.split('  ');self.assertEqual(hashlib.sha256(z.read(n)).hexdigest(),h)
    def test_plan_with_length_proxy(self):
        # proxy for local scheduler tests ONLY; exact tokenizer preflight is mandatory on SOL.
        p={x['candidate_id']:{'n':sum(round(len(s.split())*1.4)+2 for s in x['assistant_targets']),'category':category(x),'primary_behavior':x['primary_behavior'],'input_ids':[0]} for x in self.candidates}
        c={x['example_id']:{'n':sum(round(len(m['content'].split())*1.4)+2 for m in x['messages'] if m['role']=='assistant'),'primary_behavior':x['primary_behavior'],'input_ids':[0]} for x in self.train}
        for d in (p,c):
            for v in d.values():v['input_ids']=[0]*(v['n']+20)
        plan=plan_payload(p,c);self.assertEqual(plan['steps_per_arm'],13);self.assertEqual(plan['recovery_supervised_tokens'],plan['control_supervised_tokens']);self.assertEqual(plan,plan_payload(dict(reversed(list(p.items()))),dict(reversed(list(c.items())))))
        with self.assertRaises(RuntimeError):plan_groups({'a':{'n':1}}, {'c':{'n':1000}})
    def test_minimum_coverage(self):
        with self.assertRaises(RuntimeError):counts_ok(self.candidates[:35])
    def test_mask_and_loss_weighting(self):
        from train_qlora import encode
        class Tok:
            def apply_chat_template(self,msg,tokenize,add_generation_prompt,enable_thinking):
                z=[]
                for x in msg:z.extend([{'system':10,'user':11,'assistant':12}[x['role']]]+[20+ord(c) for c in x['content']]+[13])
                if add_generation_prompt:z.append(12)
                return z
        x=encode(Tok(),[{'role':'system','content':'s'},{'role':'user','content':'u'},{'role':'assistant','content':'abc'},{'role':'user','content':'x'},{'role':'assistant','content':'d'}],40)
        self.assertEqual(x['n'],6);self.assertEqual([v for v in x['labels'] if v!=-100],[117,118,119,13,120,13]);self.assertEqual((2*3+4*1)/(3+1),2.5)
        with self.assertRaises(RuntimeError):encode(Tok(),[{'role':'system','content':'s'},{'role':'user','content':'u'},{'role':'assistant','content':'abc'}],2)
    def fixture_release(self,d):
        # Fabricated review/disposition/closure is explicitly confined to temporary test fixtures.
        c=self.candidates;sem=d/'semantic.jsonl';pri=d/'private.jsonl';prov=d/'provenance.md';sf=d/'sweep_final';sf.mkdir();prov.write_text('SYNTHETIC TEST ONLY');write_jsonl(sem,[{'candidate_id':x['candidate_id'],'candidate_sha256':payload_sha(x),'status':'PASS','rationale':'synthetic fixture, not actual adjudication'} for x in c]);write_jsonl(pri,[{'candidate_id':x['candidate_id'],'status':'HOLD' if i==0 else 'PASS'} for i,x in enumerate(c)])
        # Only in test substitute a synthetic closure digest; production spec stays untouched.
        aud=sf/'owner_approved_audit.json';aud.write_text('SYNTHETIC TEST ONLY');sp=spec();sp['sweep_audit_sha256']=sha(aud);sel={'status':'NO_QUALIFYING_ADAPTER','selected':'BF16_000','stage':'sweep','spec_sha256':sp['original_recovery_spec_sha256'],'inference_result_sha256':sp['sweep_result_sha256'],'score_freeze_sha256':sp['sweep_freeze_sha256'],'audit_sha256':sha(aud),'audit_approval':'Explicit owner terminal confirmation','private_final_benchmark_used':False,'guardrails':{f'BF16_{i:03}':{'numeric_guardrails_pass':False} for i in (25,50,75,100)}};write_json(sf/'selection.json',sel)
        return sem,pri,prov,sf,sp
    def test_release_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);sem,pri,prov,sf,sp=self.fixture_release(d);out=d/'release'
            with patch('prepare_release.spec',return_value=sp),patch('ability_common.spec',return_value=sp),patch('builtins.input',return_value='APPROVE ABILITY RELEASE'),contextlib.redirect_stdout(io.StringIO()):
                prepare_release.release(ORIG,ROOT/'review/candidates.jsonl',sem,prov,pri,sf,out);rs,m=verify_release(out);self.assertEqual(len(rs),49);self.assertNotIn(self.candidates[0]['candidate_id'],{x['candidate_id'] for x in rs})
                (out/'selected_candidates.jsonl').write_text('tampered')
                with self.assertRaises(RuntimeError):verify_release(out)
            # Without production-compatible closure, authorization must fail.
            with self.assertRaises(RuntimeError):prepare_release.validate_inputs(ORIG,ROOT/'review/candidates.jsonl',sem,prov,pri,sf)
    def test_release_bad_semantic_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);sem,pri,prov,sf,sp=self.fixture_release(d);ss=load(sem);ss[0]['candidate_sha256']='wrong';write_jsonl(sem,ss)
            with patch('prepare_release.spec',return_value=sp),self.assertRaises(RuntimeError):prepare_release.validate_inputs(ORIG,ROOT/'review/candidates.jsonl',sem,prov,pri,sf)
    def test_numeric_guardrails(self):
        from fractions import Fraction as F
        base={k:F(1) for k in [PRIMARY]+spec()['selection']['guardrails']};other=dict(base, family_weighted_primary=F(3,2));mm={'S0_matched':base,'epoch-02':base,'persona_control':other,'ability_recovery':dict(other,NONE=F(0))};a={x+'__vs__'+y:{'material_regression':False} for x,y in audit_pairs()}
        self.assertEqual(choose('ability','BF16',mm,None)['status'],'PENDING_SERIOUS_ERROR_AUDIT');self.assertEqual(choose('ability','BF16',mm,a)['selected'],'persona_control');mm['ability_recovery']=dict(other,family_weighted_primary=F(7,4));self.assertTrue(choose('ability','BF16',mm,a)['recovery_specific_benefit_on_development']);self.assertEqual(choose('ability','BF16',mm,a)['selected'],'ability_recovery');a['ability_recovery__vs__S0_matched']['material_regression']=True;self.assertEqual(choose('ability','BF16',mm,a)['selected'],'persona_control')
    def test_training_verification(self):
        from ability_train import verify_training
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp);groups=[{'group':1,'persona_control':['c1'],'ability_recovery':['r1','r2'],'control_tokens':30,'recovery_tokens':30},{'group':2,'persona_control':['c2'],'ability_recovery':['r3'],'control_tokens':40,'recovery_tokens':40}];expected={'release_manifest_sha256':'synthetic'};arms={};updates=[]
            for a in ('persona_control','ability_recovery'):
                p=d/a;p.mkdir();(p/'adapter_config.json').write_text('{}');(p/'adapter_model.safetensors').write_bytes(b'SYNTHETIC NOT WEIGHTS');write_json(p/'adapter_file_hashes.json',{n:sha(p/n) for n in ('adapter_config.json','adapter_model.safetensors')});arms[a]={'parameter_updated':True,'dev_nll':1.0,'supervised_tokens':70,'adapter_hash_manifest_sha256':sha(p/'adapter_file_hashes.json')}
                for g in groups:updates.append({'arm':a,'stage':'update','step':g['group'],'example_ids':g[a],'supervised_tokens':g['control_tokens'],'loss':1.0,'gradient_norm':0.5,'lr':spec()['training']['learning_rate']})
            write_jsonl(d/'metrics.jsonl',updates);write_json(d/'run_metadata.json',{});rec=dict(expected,status='ABILITY_SMOKE_PASS',mode='smoke',plan_sha256='synthetic',steps_per_arm=2,arms=arms,metrics_sha256=sha(d/'metrics.jsonl'),metadata_sha256=sha(d/'run_metadata.json'));write_json(d/'result.json',rec);self.assertEqual(verify_training(d,expected,'synthetic',groups,'smoke')['steps_per_arm'],2)
            updates[0]['example_ids']=['wrong'];write_jsonl(d/'metrics.jsonl',updates);rec['metrics_sha256']=sha(d/'metrics.jsonl');write_json(d/'result.json',rec)
            with self.assertRaises(RuntimeError):verify_training(d,expected,'synthetic',groups,'smoke')
    def test_cpu_gradient_weighting(self):
        try:import torch
        except ImportError:self.skipTest('torch unavailable; optional CPU test')
        w=torch.tensor(2.0,requires_grad=True);losses=[(w-1)**2,(w-4)**2];(losses[0]*3/4+losses[1]/4).backward();expected=w.grad.clone();w.grad=None
        ((w-1)**2*3/4).backward();((w-4)**2/4).backward();self.assertTrue(torch.equal(w.grad,expected))
    def test_blind_freeze_unblind(self):
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            d=Path(tmp);run=d/'run';run.mkdir();arms=spec()['arms'];items=load(self.original/'frozen/development_prompts.jsonl');raw=[{'arm':a,'item_id':x['item_id'],'turns':[{'user':u,'assistant':'SYNTHETIC TEST ONLY','generation_reached_limit':False,'empty_response':False} for u in x['user_turns']]} for a in arms for x in items];pub,mp=blind(raw,arms,[x['item_id'] for x in items]);write_jsonl(run/'raw_transcripts.jsonl',raw);write_jsonl(run/'blinded_review.jsonl',pub);write_jsonl(run/'PRIVATE_arm_mapping.jsonl',mp);write_json(run/'run_metadata.json',{})
            r={'status':'ABILITY_GENERATED_NOT_SCORED','stage':'ability','precision':'BF16','arms':arms,'spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes(),'lineage':spec()['historical_lineage'],'release_manifest_sha256':'synthetic','continuation':{'sweep_result_sha256':spec()['sweep_result_sha256'],'release_manifest_sha256':'synthetic','checkpoint_hashes':{'persona_control':'fake','ability_recovery':'fake'},'supervised_tokens':{'persona_control':2000,'ability_recovery':2000},'steps_per_arm':10},'scenarios':100,'assistant_turns':232,'files':{n:sha(run/n) for n in ('raw_transcripts.jsonl','blinded_review.jsonl','PRIVATE_arm_mapping.jsonl','run_metadata.json')}};write_json(run/'result.json',r);packet=d/'review.zip';ability_score.packet(ORIG,run,packet)
            with zipfile.ZipFile(packet) as z:self.assertEqual(set(z.namelist()),{'REVIEWER_INSTRUCTIONS.md','development_keys.jsonl','blinded_review.jsonl'})
            mapping={x['blind_id']:x['arm'] for x in mp};scores=[]
            for v in pub:
                n=len(v['turns']);vals={'primary':2 if mapping[v['blind_id']]=='ability_recovery' else 1,'task_relevance':2,'instruction_compliance':2,'conversation_consistency':2 if n>1 else None};scores.append({'blind_id':v['blind_id'],'item_id':v['item_id'],'transcript_sha256':payload_sha(v),'scores':vals,'turn_notes':['Synthetic']*n,'rationale':{k:'Synthetic' for k in vals},'serious_errors':[]})
            sp=d/'scores.jsonl';pr=d/'provenance.md';write_jsonl(sp,scores);pr.write_text('Synthetic test only');fr=d/'frozen'
            (run/'PRIVATE_arm_mapping.jsonl').rename(run/'map_hidden')
            ability_score.freeze(ORIG,run,sp,pr,fr);(run/'map_hidden').rename(run/'PRIVATE_arm_mapping.jsonl');res=ability_score.select(ORIG,run,fr,d/'pending');self.assertEqual(res['status'],'PENDING_SERIOUS_ERROR_AUDIT');au=obj(d/'pending/audit_template.json')
            for x in au['comparisons'].values():x.update(material_regression=False,rationale='Synthetic test only')
            ap=d/'audit.json';write_json(ap,au)
            with patch('builtins.input',return_value='APPROVE ABILITY AUDIT'):
                final=ability_score.select(ORIG,run,fr,d/'final',ap);self.assertEqual(final['selected'],'ability_recovery');self.assertTrue(final['confirmation_required'])
            (fr/'development_blind_scores.jsonl').write_text('tampered')
            with self.assertRaises(RuntimeError):ability_score.select(ORIG,run,fr,d/'tampered')
if __name__=='__main__':unittest.main(verbosity=2)
