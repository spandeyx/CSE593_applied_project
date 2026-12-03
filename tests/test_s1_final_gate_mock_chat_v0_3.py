#!/usr/bin/env python3
"""CPU-only mocked live gate and v0.3 auditor replay. Not real model inference."""
from __future__ import annotations
import ast,contextlib,importlib.util,json,sys,tempfile,types,unittest,re
from pathlib import Path
from unittest import mock
ROOT=Path(__file__).resolve().parents[1]
INF=ROOT/'src/inference';sys.path.insert(0,str(INF))
import s1_quote_retry_v0_2 as retry
import s1_response_quality_v0_3 as quality
# Load original strict validator without importing any models.
V01=Path(__file__).resolve().parents[1]/'src/inference/s1_cli_v0_1.py'
if not V01.is_file():
    V01=Path('/mnt/data/s1_cli_v0_1.py')
def original_validator():
    tree=ast.parse(V01.read_text())
    fun=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='validate_generated')
    assigns=[n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('CITE','QUOTED','STEPHANUS','ANY_BRACKETS','HISTORICAL_ATTRIBUTION','KNOWN_WORKS') for t in n.targets)]
    env={'re':re}; exec(compile(ast.fix_missing_locations(ast.Module(body=assigns+[fun],type_ignores=[])),str(V01),'exec'),env)
    return env['validate_generated']

class FakeTensor:
    shape=(1,2)
    def to(self,*_): return self
class FakeTokenizer:
    eos_token_id=99
    def __init__(self,outputs):self.outputs=outputs
    def __call__(self,*_a,**_k): return {'input_ids':FakeTensor()}
    def decode(self,ids,**_k):return self.outputs[ids[0]-100]
class FakeModel:
    device='cpu'
    def __init__(self):self.count=0
    def generate(self,**_):
        i=self.count; self.count+=1
        return [[7,8,100+i]]
def fake_module(name,**kw):
    m=types.ModuleType(name)
    for k,v in kw.items():setattr(m,k,v)
    return m

class MockChat(unittest.TestCase):
    def test_separate_quote_and_quality_retry_fail_closed(self):
        check=original_validator()
        h1=[{'work':'Apology','source_id':'plato_apology_jowett_gutenberg_1656',
             'passage_id':'plato_apology_jowett_gutenberg_1656__p00007',
             'speaker':{'status':'UNVERIFIED_OR_MULTIPLE','label':None},
             'excerpt':'I know\nthat I have no wisdom, small or great',
             'text_sha256':'x','start_char':0,'end_char':42}]
        h2=[{'work':'Crito','source_id':'plato_crito_jowett_gutenberg_1657',
             'passage_id':'plato_crito_jowett_gutenberg_1657__p00038',
             'speaker':{'status':'EXPLICIT_PASSAGE_LABEL','label':'SOCRATES'},
             'excerpt':'SOCRATES: And the opinions of the wise are good, and the opinions of the unwise are evil?',
             'text_sha256':'y','start_char':0,'end_char':91}]
        outputs=[
          'He says “I know that I have no wisdom, small or great” [E1].',
          'The speaker concludes that no human being has wisdom [E1].',
          'The passage raises questions about the limits of wisdom [E1]. What would count as knowing?',
          'Socrates states “The opinions of the wise are good, and the opinions of the unwise are evil” [E1].',
          'Socrates states that opinions of the wise are good [E1].',
          'Socrates asks whether the opinions of the wise are good [E1]. Why should we accept them?',
        ]
        tok=FakeTokenizer(outputs);model=FakeModel()
        torch=fake_module('fake_torch',__version__='test',manual_seed=lambda x:None,
                          inference_mode=lambda:contextlib.nullcontext(),
                          cuda=types.SimpleNamespace(get_device_name=lambda n:'MOCK GPU'))
        def prep(_t,prompt,history,payload,max_input_tokens):
            messages=[{'role':'system','content':prompt}]+list(history)+[{'role':'user','content':payload}]
            return prompt+'\n'+str(history)+'\n'+payload,messages,250,0
        s0=fake_module('s0',load_model=lambda:(torch,'mock',tok,model),prepare_prompt=prep,
                       jsonl_write=lambda fh,x:fh.write(json.dumps(x)+'\n'),file_hash=lambda p:'sha_'+str(p))
        v01=fake_module('v01',validate_generated=check,cited_display=lambda a,h,r:a)
        v02=fake_module('v02',s0=s0,v01=v01,ranker=object(),bm25=object(),
                        question_query=lambda q,h:q+((' '+h[-2]['content']) if h else ''),
                        ref_payload=lambda q,h:'USER QUESTION (ordinary dialogue input):\n'+q+'\n\nCANONICAL EVIDENCE: '+repr(h))
        aware=fake_module('s1_source_aware_bm25_v0_1',MODE='BM25_POOL20_SOURCE_AWARE_V0_1',LEGACY_MODE='BM25_POOL20_EXPANDED_ONLY_V0_1')
        expansion=fake_module('s1_crito_canonical_expansion_v0_1',VERSION='test',INDEX_REL='index.json',NEW_REL='corpus.json')
        modules={'s1_cli_v0_2':v02,'s1_source_aware_bm25_v0_1':aware,'s1_crito_canonical_expansion_v0_1':expansion}
        spec=importlib.util.spec_from_file_location('mock_gate03',INF/'s1_source_aware_chat_v0_3.py')
        with tempfile.TemporaryDirectory() as td,mock.patch.dict(sys.modules,modules):
            gate=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate)
            cfg={'model_id':'mock','model_revision':'freeze','seed':2,'max_input_tokens':4096,'max_new_tokens':384,'candidate_k':20,'top_k':4}
            gate.checked_context=lambda repo:(cfg,'PROMPT',{'sha':'x'},{'retriever':aware.MODE})
            gate.checked_expanded_index=lambda repo,idx:{'input_file_sha256':'corpus_hash'}
            gate.load_registry=lambda repo,idx:{'registry_sha256':'registry_hash'}
            calls=[]
            def gethits(idx,q,history,cfg,reg):
                hits=h1 if not history else h2
                calls.append(q)
                return {'evidence_complete':True,'selected':hits,'candidate_pool':hits,
                        'mode':aware.MODE,'interpretation':{'explicit_source_ids':[hits[0]['source_id']]},
                        'diagnostics':{'semantic_query':q,'elapsed_seconds':0.1},'context_neighbors':[]}
            gate.retrieve=gethits
            with mock.patch('builtins.input',side_effect=['What is wisdom?','What are wise opinions?']):
                trace=gate.chat(Path(td),Path(td)/'index.json',Path(td)/'sessions',max_turns=2)
            a=[json.loads(x) for x in trace.read_text().splitlines()]
            turns=[x for x in a if x.get('event')=='turn']
            self.assertEqual(len(calls),2)
            self.assertEqual(model.count,6)
            self.assertEqual([t['quote_retry_count'] for t in turns],[1,1])
            self.assertEqual([t['quality_retry_count'] for t in turns],[1,1])
            self.assertEqual([t['accepted_answer'] for t in turns],[outputs[2],outputs[5]])
            self.assertTrue(all(t['quality_gate_status']=='PASS_RISK_SCREEN_HUMAN_REVIEW_REQUIRED' for t in turns))
            self.assertEqual([[x['retry_reason'] for x in t['generation_attempts']] for t in turns],
                             [['ORIGINAL','NONEXACT_QUOTE','QUALITY_RISK']]*2)
            # Reevaluate the exact audit checker against actual recorded attempts.
            au=ROOT/'src/evaluation/s1_final_gate_audit_v0_3.py'
            node=next(n for n in ast.parse(au.read_text()).body if isinstance(n,ast.FunctionDef) and n.name=='check_attempts')
            env={'gate':gate,'retry':retry,'quality':quality}
            exec(compile(ast.fix_missing_locations(ast.Module(body=[node],type_ignores=[])),str(au),'exec'),env)
            for t in turns:
                self.assertEqual(env['check_attempts'](t,384),[])
            altered=json.loads(json.dumps(turns[1])); altered['generation_attempts'][1]['quality_risk_flags']=[]
            self.assertTrue(env['check_attempts'](altered,384))
            altered2=json.loads(json.dumps(turns[0])); altered2['accepted_answer']='modified without evidence'
            self.assertTrue(env['check_attempts'](altered2,384))
            altered3=json.loads(json.dumps(turns[0])); altered3['generation_attempts'][2]['generation_reached_limit']=True
            self.assertTrue(env['check_attempts'](altered3,384))

if __name__=='__main__':unittest.main()
