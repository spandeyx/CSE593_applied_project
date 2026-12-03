#!/usr/bin/env python3
import unittest,tempfile,sys,os,json,copy,zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).parent/'runtime'))
from recovery_common import *
from recovery_inference import set_strength
from recovery_score import freeze,packet,select,validate_audit

def m(v):return {k:Fraction(v) for k in (PRIMARY,*GUARDS)}
def audit(stage,precision=None):return {a+'__vs__'+b:{'material_regression':False,'rationale':'synthetic test'} for a,b in audit_pairs(stage,precision)}
class Layer:
    def __init__(self):self.lora_A={'default':1};self.lora_B={'default':1};self.scaling={'default':2};self.merged=False;self.disable_adapters=False
class FakeModel:
    def __init__(self):self.layers=[('x',Layer()),('y',Layer())]
    def named_modules(self):return self.layers
class Tests(unittest.TestCase):
    def test_scale(self):
        for s in (0,.25,.5,.75,1):
            f=FakeModel();self.assertEqual(set_strength(f,s,{'x.lora_A.weight','y.lora_A.weight'}),2);self.assertTrue(all(l.scaling['default']==2*s for _,l in f.layers))
    def test_missing_layer(self):
        with self.assertRaises(RuntimeError):set_strength(FakeModel(),.5,{'x.lora_A.weight'})
    def test_precision(self):
        mm={a:m('1') for a in arms_for('precision')};mm['NF4_100']=m('1.5');self.assertEqual(choose('precision',None,mm,audit('precision'))['precision_selected'],'NF4');mm['NF4_000']['NONE']=Fraction(0);self.assertEqual(choose('precision',None,mm,audit('precision'))['precision_selected'],'BF16');self.assertIsNone(choose('precision',None,mm,None)['precision_selected'])
    def test_sweep_ties_and_none(self):
        mm={a:m('1') for a in arms_for('sweep','BF16')};mm['BF16_025']=m('1.5');mm['BF16_050']=m('1.5');self.assertEqual(choose('sweep','BF16',mm,audit('sweep','BF16'))['selected'],'BF16_025');mm['BF16_025']['NONE']=Fraction('0.5');self.assertEqual(choose('sweep','BF16',mm,audit('sweep','BF16'))['selected'],'BF16_050');mm['BF16_050']=m('1');self.assertEqual(choose('sweep','BF16',mm,audit('sweep','BF16'))['selected'],'BF16_000')
    def test_nf4_dual_control(self):
        mm={a:m('1') for a in arms_for('sweep','NF4')};mm['BF16_000']=m('1.5');mm['NF4_025']=m('1.25');self.assertEqual(choose('sweep','NF4',mm,audit('sweep','NF4'))['selected'],'BF16_000');mm['NF4_025']=m('2');au=audit('sweep','NF4');au['NF4_025__vs__BF16_000']['material_regression']=True;self.assertEqual(choose('sweep','NF4',mm,au)['selected'],'BF16_000')
    def test_audit_requires_complete(self):
        t={'status':'DRAFT_NOT_APPROVED','spec_sha256':'x','result_sha256':'y','score_freeze_sha256':'z','flags_sha256':'p','flags':[{'flag_id':'a','disposition':None,'rationale':''}],'comparisons':{'a__vs__b':{'material_regression':None,'rationale':''}}}
        with self.assertRaises(RuntimeError):validate_audit(t,t)
        a=copy.deepcopy(t);a['flags'][0].update(disposition='SUPPORTED',rationale='test');a['comparisons']['a__vs__b'].update(material_regression=False,rationale='test');validate_audit(a,t)
    def test_full_cpu_workflow(self):
        original=os.environ.get('ORIGINAL_EXP');self.assertTrue(original,'Set ORIGINAL_EXP to original execution directory');original=Path(original);items=load(original/'runtime/frozen/development_prompts.jsonl');arms=arms_for('precision');rows=[]
        for a in arms:
            for i in items:rows.append({'arm':a,'item_id':i['item_id'],'turns':[{'user':u,'assistant':'Synthetic fixture, not a real generation','generation_reached_limit':False,'empty_response':False} for u in i['user_turns']]})
        b,mp=blind(rows,arms,[i['item_id'] for i in items]);am={x['blind_id']:x['arm'] for x in mp};scores=[]
        for v in b:
            s={k:(2 if am[v['blind_id']]=='NF4_100' else 1) for k in ['primary','task_relevance','instruction_compliance','conversation_consistency']};s['conversation_consistency']=None if len(v['turns'])==1 else s['conversation_consistency'];scores.append({'blind_id':v['blind_id'],'item_id':v['item_id'],'transcript_sha256':payload_sha(v),'scores':s,'turn_notes':['fixture']*len(v['turns']),'rationale':{k:'fixture' for k in s},'serious_errors':[]})
        with tempfile.TemporaryDirectory() as td:
            p=Path(td);run=p/'run';run.mkdir();write_jsonl(run/'raw_transcripts.jsonl',rows);write_jsonl(run/'blinded_review.jsonl',b);write_jsonl(run/'PRIVATE_arm_mapping.jsonl',mp);write_json(run/'run_metadata.json',{});write_json(run/'result.json',{'status':'RECOVERY_GENERATED_NOT_SCORED','stage':'precision','precision':None,'arms':arms,'spec_sha256':sha(SPEC_PATH),'code_hashes':code_hashes(),'lineage':spec()['historical_lineage'],'scenarios':100,'assistant_turns':232,'files':{f:sha(run/f) for f in ['raw_transcripts.jsonl','blinded_review.jsonl','PRIVATE_arm_mapping.jsonl','run_metadata.json']}});write_jsonl(p/'scores.jsonl',scores);(p/'prov.md').write_text('Synthetic test')
            packet(original,run,p/'review.zip');self.assertEqual(set(zipfile.ZipFile(p/'review.zip').namelist()),{'REVIEWER_INSTRUCTIONS.md','development_keys.jsonl','blinded_review.jsonl'})
            # Move private mapping away: freeze must not read it.
            (run/'PRIVATE_arm_mapping.jsonl').rename(p/'mapping');freeze(original,run,p/'scores.jsonl',p/'prov.md',p/'frozen');(p/'mapping').rename(run/'PRIVATE_arm_mapping.jsonl');s=select(original,run,p/'frozen',p/'pending');self.assertEqual(s['status'],'PENDING_SERIOUS_ERROR_AUDIT');a=obj(p/'pending/audit_template.json');a['comparisons']=audit('precision');write_json(p/'audit.json',a)
            with patch('builtins.input',return_value='APPROVE RECOVERY AUDIT'):s=select(original,run,p/'frozen',p/'final',p/'audit.json')
            self.assertEqual(s['precision_selected'],'NF4');(p/'frozen/development_blind_scores.jsonl').write_text('tampered');
            with self.assertRaises(RuntimeError):select(original,run,p/'frozen',p/'bad')
if __name__=='__main__':unittest.main(verbosity=2)
