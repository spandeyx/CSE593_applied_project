"""Offline adapter/audit integration with synthetic source-exact evidence only."""
import copy
import importlib.util
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'src'/'retrieval'))
sys.path.insert(0,str(REPO/'src'/'corpus_structure'))
import s1_source_aware_bm25_v0_1 as aware


def load_module(path, name):
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    sys.modules[name]=obj
    spec.loader.exec_module(obj)
    return obj

class IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        faked=types.ModuleType('s1_cli_v0_2')
        faked.s0=types.SimpleNamespace(file_hash=lambda p:'synthetic-file-hash')
        faked.v01=types.SimpleNamespace(ref_payload=lambda q,h:'CANONICAL EVIDENCE\n'+str([x['passage_id'] for x in h]))
        faked.bm25=object()
        faked.ranker=object()
        faked.question_query=lambda q,history: q+(' '+next((m['content'] for m in reversed(history) if m['role']=='user'),'') if history else '')
        faked.ref_payload=lambda q,h: faked.v01.ref_payload(q,h)
        with patch.dict(sys.modules,{'s1_cli_v0_2':faked}):
            cls.chat=load_module(REPO/'src/inference/s1_source_aware_chat_v0_1.py','_test_phase1_chat')
        cls.audit=load_module(REPO/'src/evaluation/s1_source_aware_phase1_audit_v0_1.py','_test_phase1_audit')
        # Build fixture from first regression test module in test search path.
        import test_s1_source_aware_phase1_v0_1 as fixture_module
        cls.index=fixture_module.fixture()
        cls.registry=aware.source_registry(cls.index)

    def test_chat_retrieval_and_prompt_context_boundary(self):
        cfg={'candidate_k':20,'top_k':4,'tradition':'PLATO','max_excerpt_chars':900}
        r=self.chat.retrieve(self.index,'In Apology, what is wisdom?',[],cfg,self.registry)
        self.assertTrue(r['selected'])
        self.assertEqual({h['work'] for h in r['selected']},{'Apology'})
        payload=self.chat.payload_with_optional_context('In Apology, what is wisdom?',r,False)
        self.assertNotIn('NON-CITABLE NEIGHBORING',payload)
        context_payload=self.chat.payload_with_optional_context('In Apology, what is wisdom?',r,True)
        if r['context_neighbors']:
            self.assertIn('NON-CITABLE NEIGHBORING',context_payload)

    def test_no_minilm_import_or_construction(self):
        import inspect
        text=(REPO/'src/inference/s1_source_aware_chat_v0_1.py').read_text()
        self.assertNotIn('CrossEncoderScorer(',text)
        self.assertNotIn('ranker.rerank(',text)
        self.assertIn('retrieved = retrieve(index, question, history, cfg, registry)',text)

    def test_auditor_accepts_good_trace_and_rejects_forged_evidence(self):
        result=aware.retrieve(self.index,'In Apology, what is wisdom?',self.registry)
        hits=result['selected']
        with tempfile.TemporaryDirectory() as tmp:
            repo=Path(tmp)
            (repo/'configs/s1').mkdir(parents=True)
            (repo/'configs/s1/s1_source_aware_aliases_v0_1.json').write_text(json.dumps({'version':aware.VERSION,'aliases':[]}))
            trace=repo/'trace.jsonl'
            header={'event':'s1_session_start','schema_version':'S1_SOURCE_AWARE_CHAT_V0_1',
                'canonical_input_sha256':'fixture-only','canonical_index_sha256':'synthetic-file-hash',
                'source_registry_sha256':self.registry['registry_sha256'],
                'corpus_expansion_version':self.audit.expansion.VERSION}
            t={'event':'turn','turn_index':1,'retriever':result['mode'],
              'user':'In Apology, what is wisdom?', 'source_interpretation':result['interpretation'],
              'source_registry_sha256':self.registry['registry_sha256'],
              'retrieval_query':result['diagnostics']['semantic_query'],
              'retrieval_previous_user_question':None,
              'retrieval_legacy_query':'In Apology, what is wisdom?',
              'retrieval_diagnostics':result['diagnostics'], 'retrieved_passages':hits,
              'bm25_candidate_pool_passage_ids':[h['passage_id'] for h in result['candidate_pool']],
              'bm25_pool_top4_passage_ids':[h['passage_id'] for h in hits],
              'context_neighbors_non_citable':result['context_neighbors'],
              'retrieval_status':'MATCH','crossencoder_called':False,
              'accepted_answer':'Socrates does not claim comprehensive wisdom [E1].',
              'verified_citation_indices':[1], 'citation_validation':'PASS_MECHANICAL_CITATION_CHECKS_ONLY'}
            trace.write_text(json.dumps(header)+'\n'+json.dumps(t)+'\n')
            with patch.object(self.audit.expansion,'load_versioned_index',return_value=self.index),patch.object(self.audit,'sha',return_value='synthetic-file-hash'):
                report,review=self.audit.audit_trace(repo,trace)
                self.assertEqual(report['status'],'PASS_MECHANICAL_HUMAN_REVIEW_PENDING')
                self.assertEqual(len(review),1)
                ta=copy.deepcopy(t)
                ta['retrieved_passages'][0]['excerpt']='FABRICATED'
                trace.write_text(json.dumps(header)+'\n'+json.dumps(ta)+'\n')
                report,_=self.audit.audit_trace(repo,trace)
                self.assertEqual(report['status'],'BLOCKED')
                self.assertTrue(any('provenance' in x for x in report['problems']))

if __name__=='__main__':unittest.main()
