#!/usr/bin/env python3
"""Deterministic CPU-only mocked two-turn integration test; NOT real Qwen inference."""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
INF = ROOT/'src/inference'
sys.path.insert(0,str(INF))
import s1_quote_retry_v0_2 as retry
from test_s1_final_gate_quote_retry_v0_2 import original_validator


class FakeTensor:
    shape=(1,2)
    def to(self,*_):return self


class FakeTokenizer:
    eos_token_id=99
    def __init__(self,outputs):self.outputs=outputs
    def __call__(self,*_a,**_k):return {'input_ids':FakeTensor()}
    def decode(self,ids,**_k):return self.outputs[ids[0]-100]


class FakeModel:
    device='cpu'
    def __init__(self):self.count=0
    def generate(self,**_):
        i=self.count
        self.count+=1
        return [[7,8,100+i]]


def fake_module(name,**kw):
    v=types.ModuleType(name)
    for k,val in kw.items():setattr(v,k,val)
    return v


class TwoTurnMockTest(unittest.TestCase):
    def test_retry_preserves_full_raw_audit_chain_and_scope(self):
        v=original_validator()
        h1=[{'work':'Apology','source_id':'plato_apology_jowett_gutenberg_1656',
             'passage_id':'plato_apology_jowett_gutenberg_1656__p00007',
             'speaker':{'status':'UNVERIFIED_OR_MULTIPLE','label':None},
             'excerpt':'I know\nthat I have no wisdom, small or great',
             'text_sha256':'x','start_char':0,'end_char':43}]
        h2=[{'work':'Crito','source_id':'plato_crito_jowett_gutenberg_1657',
             'passage_id':'plato_crito_jowett_gutenberg_1657__p00038',
             'speaker':{'status':'EXPLICIT_PASSAGE_LABEL','label':'SOCRATES'},
             'excerpt':'SOCRATES: And the opinions of the wise are good, and the opinions of the\nunwise are evil?',
             'text_sha256':'y','start_char':0,'end_char':87}]
        outputs=[
            'The speaker says “I know that I have no wisdom, small or great” [E1].',
            'The passage presents its speaker as doubting possession of wisdom [E1].',
            'Socrates states “The opinions of the wise are good, and the opinions of the unwise are evil” [E1].',
            'Socrates asks whether the wise have better opinions, without yet concluding that they do [E1].',
        ]
        tokenizer=FakeTokenizer(outputs)
        model=FakeModel()
        torch=fake_module('fake_torch',__version__='test',manual_seed=lambda x:None,
                          inference_mode=lambda:contextlib.nullcontext(),
                          cuda=types.SimpleNamespace(get_device_name=lambda n:'MOCK A100'))
        def prep(_t,prompt,history,payload,max_input_tokens):
            messages=[{'role':'system','content':prompt}]+list(history)+[{'role':'user','content':payload}]
            return prompt+'\n'+repr(history)+'\n'+payload,messages,250,0
        def ref_payload(question,hits):
            return 'USER QUESTION (ordinary dialogue input):\n'+question+'\n\nCANONICAL EVIDENCE: '+repr(hits)
        def display(answer,hits,refs):return answer+'\nEXACT '+hits[refs[0]-1]['excerpt']
        s0=fake_module('s0_cli_v0_2',load_model=lambda:(torch,'fake',tokenizer,model),
                       prepare_prompt=prep,jsonl_write=lambda f,obj:f.write(json.dumps(obj)+'\n'),
                       file_hash=lambda p:'sha_'+str(p),)
        v01=fake_module('s1_cli_v0_1',validate_generated=v,cited_display=display)
        v02=fake_module('s1_cli_v0_2',s0=s0,v01=v01,ranker=object(),bm25=object(),
                        question_query=lambda q,h:q+(' '+h[-2]['content'] if h else ''),
                        ref_payload=ref_payload)
        aware=fake_module('s1_source_aware_bm25_v0_1',MODE='BM25_POOL20_SOURCE_AWARE_V0_1',LEGACY_MODE='BM25_POOL20_EXPANDED_ONLY_V0_1')
        exp=fake_module('s1_crito_canonical_expansion_v0_1',VERSION='S1_CRITO_CANONICAL_EXPANSION_V0_1',
                        INDEX_REL='existing_index.json',NEW_REL='some_corpus_file.json')
        dummy={'s1_cli_v0_2':v02,'s1_source_aware_bm25_v0_1':aware,'s1_crito_canonical_expansion_v0_1':exp}
        spec=importlib.util.spec_from_file_location('test_runtime_gate_v02',INF/'s1_source_aware_chat_v0_2.py')
        with tempfile.TemporaryDirectory() as td, mock.patch.dict(sys.modules,dummy):
            gate=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(gate)
            cfg={'model_id':'test_qwen','model_revision':'frozen','seed':20261123,'max_input_tokens':4096,'max_new_tokens':384,'candidate_k':20,'top_k':4}
            gate.checked_context=lambda repo:(cfg,'BASELINE_PROMPT',{'original_sha':'abc'}, {'retriever':'BM25_POOL20_SOURCE_AWARE_V0_1'})
            gate.checked_expanded_index=lambda repo,idx:{'input_file_sha256':'expected_canonical_sha'}
            gate.load_registry=lambda repo,idx:{'registry_sha256':'registry_sha'}
            runs=[]
            def retrieve(idx,question,history,cfg,registry):
                hits=h1 if not history else h2
                runs.append(question)
                return {'evidence_complete':True,'selected':hits,'candidate_pool':hits,
                        'mode':'BM25_POOL20_SOURCE_AWARE_V0_1',
                        'interpretation':{'explicit_source_ids':[hits[0]['source_id']]},
                        'diagnostics':{'semantic_query':question,'elapsed_seconds':0.0001},
                        'context_neighbors':[]}
            gate.retrieve=retrieve
            with mock.patch('builtins.input',side_effect=['What is wisdom?','Whose opinions?']):
                path=gate.chat(Path(td),Path(td)/'existing_index.json',Path(td)/'sessions',max_turns=2)
            events=[json.loads(line) for line in path.read_text().splitlines()]
            turns=[t for t in events if t.get('event')=='turn']
            self.assertEqual(len(runs),2)   # retrieval only once per turn, not on retry
            self.assertEqual(model.count,4) # quote rejection causes one retry per turn
            self.assertEqual(len(turns),2)
            self.assertEqual([t['quote_retry_count'] for t in turns],[1,1])
            self.assertEqual([len(t['generation_attempts']) for t in turns],[2,2])
            self.assertEqual([t['citation_validation'] for t in turns],['PASS_MECHANICAL_CITATION_CHECKS_ONLY']*2)
            self.assertEqual([t['accepted_answer'] for t in turns],[outputs[1],outputs[3]])
            for t in turns:
                self.assertNotEqual(t['generation_attempts'][0]['actual_model_prompt_sha256'],
                                    t['generation_attempts'][1]['actual_model_prompt_sha256'])
                self.assertEqual(t['generation_attempts'][0]['verified_citation_indices'],[])
                self.assertEqual(t['generation_attempts'][0]['citation_validation'],retry.NONEXACT_QUOTE_REASON)
                self.assertFalse(t['generation_attempts'][0]['accepted'])
                self.assertTrue(t['generation_attempts'][1]['accepted'])
            self.assertEqual(events[0]['runtime_version'],gate.VERSION)
            self.assertEqual(events[0]['schema_version'],gate.SCHEMA_COMPAT_VERSION)
            # Evaluate the new auditor's attempt-integrity function against the real
            # runtime trace schema without importing the actual corpus or Qwen.
            aud_file=ROOT/'src/evaluation/s1_final_gate_audit_v0_2.py'
            aud_ast=ast.parse(aud_file.read_text(encoding='utf-8'))
            checker=next(n for n in aud_ast.body if isinstance(n,ast.FunctionDef) and n.name=='check_attempts')
            check_mod=ast.Module(body=[checker],type_ignores=[])
            ast.fix_missing_locations(check_mod)
            check_env={'gate':gate,'retry':retry}
            exec(compile(check_mod,'<attempt-check regression>','exec'),check_env)
            for t in turns:
                self.assertEqual(check_env['check_attempts'](t),[])
            tampered=json.loads(json.dumps(turns[0]))
            tampered['generation_attempts'][0]['accepted']=True
            self.assertTrue(check_env['check_attempts'](tampered))
            tampered2=json.loads(json.dumps(turns[1]))
            tampered2['citation_validation']='INJECTED_FAKE_PASS'
            self.assertTrue(check_env['check_attempts'](tampered2))


if __name__=='__main__':unittest.main()
