"""S1 v0.2 offline regression tests; no downloads, no GPU, no model inference."""
import csv
import hashlib
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/inference'))
sys.path.insert(0,str(ROOT/'src/retrieval'))
sys.path.insert(0,str(ROOT/'src/evaluation'))
import s1_canonical_bm25_v0_1 as bm25
import s1_bm25_reranker_v0_2 as rerank
import s1_cli_v0_2 as s1
import s1_retrieval_dev_eval_v0_2 as ev

class FakeScorer:
    def predict(self,pairs):
        return [3.0 if 'fearlessness' in passage else float(-i) for i,(_,passage) in enumerate(pairs)]

def source_row(source_id, batch_id, texts):
    return {'source_id':source_id, 'batch_id':batch_id, 'work':'Synthetic work',
            'passages':[{'passage_id':source_id+f'__p{i:05}', 'text':t,
                         'text_sha256':hashlib.sha256(t.encode()).hexdigest()}
                        for i,t in enumerate(texts,1)]}

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.repo=Path(self.tmp.name)
        self.canonical=self.repo/bm25.BATCHES_REL
        self.canonical.parent.mkdir(parents=True)
        first=['NICIAS: Courage is knowledge, not fearlessness.' if i==19 else
               'SOCRATES: Courage and fear are debated in philosophical inquiry.' for i in range(20)]
        self.canonical.write_text(json.dumps(source_row('plato_test','plato_test_b01',first))+'\n')
        self.idx_path=self.repo/bm25.INDEX_REL
        self.index=bm25.build_index(self.canonical,self.idx_path)
    def tearDown(self):self.tmp.cleanup()

    def test_version_pins_and_no_s0_replacement(self):
        cfg,prompt,pins=s1.load_context(ROOT)
        self.assertEqual(cfg['candidate_k'],20)
        self.assertEqual(cfg['max_new_tokens'],384)
        self.assertEqual(cfg['model_revision'],'abcc171021d4f320b2e7f47c6f0deca67ded870c')
        self.assertIn('a QUESTION is not an endorsement',prompt)
        self.assertIn('NO DAPT',prompt)
        self.assertEqual(pins['s1_v01_bm25_sha256'],rerank.bm25.sha((ROOT/'src/retrieval/s1_canonical_bm25_v0_1.py').read_bytes()))

    def test_twenty_candidates_and_source_cap_ablated(self):
        query='courage fear'
        base=bm25.search(self.index,query,k=8)
        pool=rerank.candidate_pool(self.index,query,candidate_k=20)
        self.assertEqual(len(pool),20)
        self.assertEqual(len(base),3)
        self.assertEqual([p['bm25_pool_rank'] for p in pool],list(range(1,21)))
        self.assertTrue(all(p['excerpt'] in next(d['text'] for d in self.index['documents'] if d['passage_id']==p['passage_id']) for p in pool))

    def test_reranker_reorders_without_changing_identity(self):
        query='courage fearlessness'
        pool=rerank.candidate_pool(self.index,query,candidate_k=20)
        selected,dt=rerank.rerank(query,pool,FakeScorer(),top_k=4)
        self.assertEqual(len(selected),4)
        self.assertTrue(any('fearlessness' in h['excerpt'] for h in selected))
        self.assertEqual(len(set(h['passage_id'] for h in selected)),4)
        self.assertTrue(all(isinstance(h['reranker_score'],float) for h in selected))
        self.assertGreaterEqual(dt,0)

    def test_reranker_fails_closed(self):
        pool=rerank.candidate_pool(self.index,'courage',candidate_k=3)
        class Bad:
            def predict(self,pairs):return [float('nan')]*len(pairs)
        with self.assertRaisesRegex(ValueError,'finite'):rerank.rerank('courage',pool,Bad())
        class Short:
            def predict(self,pairs):return []
        with self.assertRaisesRegex(ValueError,'one finite'):rerank.rerank('courage',pool,Short())

    def test_identity_and_citation_guard_from_v01(self):
        selected,_=rerank.rerank('courage',rerank.candidate_pool(self.index,'courage',4),FakeScorer())
        import s1_cli_v0_1 as v01
        self.assertEqual(v01.validate_generated('NICIAS raises a proposal. [E1]',selected)[2],
                         'PASS_MECHANICAL_CITATION_CHECKS_ONLY')
        self.assertFalse(v01.validate_generated('Socrates personally believed courage is X. [E1]',selected)[0])

    def test_metrics_manual_labels_required_and_values(self):
        qrels={'a':2,'b':1,'c':0,'d':0}
        m=ev.metrics(['b','d','a','c'],qrels)
        self.assertAlmostEqual(m['pooled_recall@4'],1.0)
        self.assertAlmostEqual(m['mrr@10'],1.0)
        self.assertGreater(m['ndcg@4'],0)
        self.assertIsNone(ev.metrics(['a'],{'a':0})['pooled_recall@4'])

    def test_real_label_template_not_filled(self):
        qs=ev.load_queries(ROOT/ev.QUERY_REL)
        self.assertEqual(len(qs),10)
        self.assertEqual(len(set(q['id'] for q in qs)),10)

    def test_blind_pool_blocks_unlabeled_and_accepts_completed_qrels(self):
        import io
        from contextlib import redirect_stdout
        querypath=self.repo/ev.QUERY_REL
        querypath.parent.mkdir(parents=True, exist_ok=True)
        querypath.write_text('\n'.join(json.dumps({"id":f"test_{i:02}", "query":"courage fear", "intent":"test"})
                                       for i in range(10))+'\n')
        out=self.repo/'audit_dev'
        cfg,prompt,pins=s1.load_context(ROOT)
        with patch.object(ev.s1,'load_context',return_value=(cfg,prompt,pins)), \
             patch.object(ev.s1,'scorer_for',return_value=FakeScorer()), \
             redirect_stdout(io.StringIO()):
            ev.prepare(self.repo,self.idx_path,out)
            csvpath=out/'blind_qrels_TO_FILL.csv'
            with self.assertRaisesRegex(ValueError,'Missing/invalid HUMAN relevance'):
                ev.evaluate(self.repo,self.idx_path,out,csvpath)
            with csvpath.open(newline='',encoding='utf-8') as f:
                rows=list(csv.DictReader(f));headers=list(rows[0])
            self.assertGreater(len(rows),0)
            for row in rows:
                row['relevance_0_1_2']='2' if row['passage_id'].endswith('00019') else '0'
            with csvpath.open('w',newline='',encoding='utf-8') as f:
                writer=csv.DictWriter(f,fieldnames=headers);writer.writeheader();writer.writerows(rows)
            ev.evaluate(self.repo,self.idx_path,out,csvpath)
            report=json.loads((out/'comparison.json').read_text())
            self.assertIn('mrr@10',report['metrics']['bm25_v01'])
            self.assertEqual(report['evaluation_scope'],'DEVELOPMENT_POOLED_NOT_POPULATION_RECALL')
            with self.assertRaisesRegex(FileExistsError,'overwrite'):
                ev.evaluate(self.repo,self.idx_path,out,csvpath)

    def test_no_model_dependency_during_preflight(self):
        with patch.object(rerank.CrossEncoderScorer,'__init__',side_effect=AssertionError('model should not load')):
            cfg,_,_=s1.load_context(ROOT)
            self.assertEqual(cfg['retriever'],'BM25_POOL20_MINILM_CROSSENCODER_V0_2')

if __name__=='__main__':unittest.main()
