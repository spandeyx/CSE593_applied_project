"""Synthetic offline tests only. They do not establish real corpus coverage."""
import contextlib
import hashlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT=Path(__file__).resolve().parents[1]/'src/evaluation/s1_final_integration_audit_v0_1.py'
spec=importlib.util.spec_from_file_location('audits1',SCRIPT)
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)

class AuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.canonical=self.root/a.CANONICAL_REL
        self.canonical.parent.mkdir(parents=True)
        self.index=self.root/a.INDEX_DEFAULT
        self.index.parent.mkdir(parents=True)
        work=['Crito','Apology','Laches']
        source_ids=['plato_crito_test','plato_apology_test','plato_laches_test']
        docs=[]
        for i in range(3466):
            j=i%3
            pid=f'{source_ids[j]}__p{i:05}'
            t=f'SOCRATES: Question about {work[j]} no {i}.'
            docs.append({'passage_id':pid,'source_id':source_ids[j], 'work':work[j], 'text':t,
                         'text_sha256':hashlib.sha256(t.encode()).hexdigest(),
                         'explicit_speaker':{'status':'EXPLICIT_PASSAGE_LABEL','label':'SOCRATES'}})
        batch=[]
        for j in range(3):
            batch.append({'batch_id':j,'source_id':source_ids[j],'work':work[j],
                          'passages':[{'passage_id':d['passage_id'],'text':d['text']}
                                      for d in docs if d['work']==work[j]]})
        self.canonical.write_text('\n'.join(json.dumps(x) for x in batch)+'\n')
        self.hash=a.sha_file(self.canonical)
        self.index.write_text(json.dumps({'input_file_sha256':self.hash,'documents':docs}))
        self.docs=docs
        self.patch=patch.object(a,'EXPECTED_CANONICAL',self.hash);self.patch.start()
    def tearDown(self):
        self.patch.stop();self.tmp.cleanup()
    def test_coverage_full_index_and_ranking_diagnostic(self):
        for qid in ('dev_r06','dev_r07'):
            pid=next(d['passage_id'] for d in self.docs if d['work']==('Crito' if qid=='dev_r06' else 'Apology'))
            path=self.root/a.COMPARISON_REL/f'{qid}_raw_s1_v02_search.json'
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(json.dumps({'canonical_source_sha256':self.hash,
                                        'v01':[], 'pool_only':[{'passage_id':pid}],
                                        'reranked':[], 'candidate_pool_passage_ids':[pid]}))
        with contextlib.redirect_stdout(io.StringIO()):code=a.coverage(self.root,a.INDEX_DEFAULT,'coverage.json')
        result=json.loads((self.root/'coverage.json').read_text())
        self.assertEqual(code,0)
        self.assertEqual(result['works']['Crito']['finding'],'INDEXED__PRESENT_IN_EXPANDED_BM25_TOP4')
        self.assertEqual(result['works']['Apology']['canonical_passage_count'],1155)
        with self.assertRaises(FileExistsError):a.coverage(self.root,a.INDEX_DEFAULT,'coverage.json')
    def test_all_works_index_missing_source_detected(self):
        data=json.loads(self.index.read_text())
        data['documents']=[d for d in data['documents'] if d['work']!='Crito']
        # Wrong doc count appropriately blocks index, before false coverage conclusion.
        self.index.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError,'Expected 3466'):
            a.load_index(self.root,a.INDEX_DEFAULT)
    def test_trace_mechanical_pass_but_no_claim_accuracy_claim(self):
        d=next(d for d in self.docs if d['work']=='Crito')
        hit={k:d[k] for k in ('passage_id','source_id','work','text_sha256')}
        hit.update({'start_char':0,'end_char':len(d['text']),'excerpt':d['text'],
                    'speaker':d['explicit_speaker']})
        ev=[{'event':'s1_session_start','canonical_input_sha256':self.hash,
             'configuration':{'retriever':'BM25_EXPANDED_POOL20_ONLY'}},
            {'event':'turn','turn_index':1,'retrieved_passages':[hit],
             'accepted_answer':'The speaker asks a question [E1].',
             'verified_citation_indices':[1],
             'citation_validation':'PASS_MECHANICAL_CITATION_CHECKS_ONLY'}]
        path=self.root/'trace.jsonl'
        path.write_text('\n'.join(json.dumps(x) for x in ev)+'\n')
        with contextlib.redirect_stdout(io.StringIO()):code=a.trace(self.root,a.INDEX_DEFAULT,'trace.jsonl','audit.json')
        result=json.loads((self.root/'audit.json').read_text())
        self.assertEqual(code,0)
        self.assertIn('HUMAN',result['status'])
        csvp=self.root/'audit_claim_attribution_review.csv'
        self.assertTrue(csvp.exists())
    def test_wrong_config_or_excerpt_rejected(self):
        d=self.docs[0]
        hit={k:d[k] for k in ('passage_id','source_id','work','text_sha256')}
        hit.update({'start_char':0,'end_char':len(d['text']),'excerpt':'FAKE','speaker':d['explicit_speaker']})
        ev=[{'event':'s1_session_start','canonical_input_sha256':self.hash,
             'configuration':{'retriever':'BM25_POOL20_MINILM_CROSSENCODER_V0_2'}},
            {'event':'turn','turn_index':1,'retrieved_passages':[hit],
             'accepted_answer':'This is a claim [E1].','verified_citation_indices':[1],
             'citation_validation':'PASS_MECHANICAL_CITATION_CHECKS_ONLY'}]
        path=self.root/'trace.jsonl';path.write_text('\n'.join(json.dumps(x) for x in ev)+'\n')
        with contextlib.redirect_stdout(io.StringIO()):code=a.trace(self.root,a.INDEX_DEFAULT,'trace.jsonl','audit.json')
        report=json.loads((self.root/'audit.json').read_text())
        self.assertNotEqual(code,0)
        self.assertTrue(any('not exact' in x for x in report['problems']))
        self.assertTrue(any('runtime mode' in x for x in report['problems']))

if __name__=='__main__':unittest.main()
