from __future__ import annotations
import copy, hashlib, json, os, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'runtime'))
from integration_core import *
from integration_runtime import audit,choose_mode


def fixture():
    vals=[('plato_crito','Crito',37,'CRITO: Yes.','CRITO'),('plato_crito','Crito',38,'SOCRATES: And the opinions of the wise are good, and the opinions of the unwise are evil?','SOCRATES'),('plato_crito','Crito',39,'CRITO: Certainly.','CRITO'),('plato_apology','Apology',7,'For I know that I have no wisdom, small or great.',None)]
    docs={};hits=[]
    for source,work,n,text,label in vals:
        pid=f'{source}__p{n:05d}';speaker={'label':label,'status':'EXPLICIT_PASSAGE_LABEL' if label else 'UNVERIFIED_OR_MULTIPLE'}
        docs[pid]={'source_id':source,'work':work,'text':text,'text_sha256':digest(text),'explicit_speaker':speaker}
        hits.append({'passage_id':pid,'source_id':source,'work':work,'excerpt':text,'text_sha256':digest(text),'speaker':speaker,'start_char':0,'end_char':len(text)})
    result={'selected':[hits[1],hits[3]],'context_neighbors':[dict(hits[0],neighbor_of=hits[1]['passage_id'],citable=False,context_only=True),dict(hits[2],neighbor_of=hits[1]['passage_id'],citable=False,context_only=True)],'interpretation':{'explicit_source_ids':[],'needs_clarification':False},'diagnostics':{},'mode':'FIXTURE'}
    return docs,result

def risk(answer,hits,reached):return ['EXCESSIVE_RESPONSE_LENGTH'] if len(answer.split())>160 else []
class FakeBackend:
    def __init__(self,answers,budget=None):self.answers=iter(answers);self.n=0;self.budget=budget
    def prepare(self,system,history,payload):
        if self.budget is not None and len(payload)>self.budget:raise InputBudgetError('Fixture budget')
        return {'input_tokens':50,'dropped_oldest_pairs':0,'prompt_sha256':digest(payload),'prompt':payload}
    def generate(self,p):
        self.n+=1;raw=next(self.answers)
        return {'raw':raw,'generated_tokens':20,'generation_reached_limit':False,'elapsed_seconds':0.0}

class Tests(unittest.TestCase):
    def setUp(self):
        self.docs,self.r=fixture();a,b=prepare_evidence(self.r,self.docs);self.h=a+b
    def validate(self,text,mode='source',requested=(),reached=False):return inspect_answer(text,self.h,mode,reached,risk,requested)
    def run_one(self,answers,mode='source',r=None):
        b=FakeBackend(answers);t=run_turn(b,'system',[],'question',mode,self.r if r is None else r,self.docs,risk);return b,t
    def test_range(self):
        self.assertEqual(normalize_citations('Claim [E2–E3].',4)[0],'Claim [E2] [E3].')
        self.assertEqual(normalize_citations('[E1-E4]',4)[0],'[E1] [E2] [E3] [E4]')
        self.assertEqual(normalize_citations('[E1, E3; E3]',4)[0],'[E1] [E3]')
    def test_invalid_range_and_brackets(self):
        for x in ('[E2–E9]','[E4–E2]','[E0]','[E1-3]','[E2,E5]','[E01]','[E1','[1]','[[E1]]'):
            with self.subTest(x=x):self.assertEqual(self.validate('Claim '+x+'.')['status'],'REJECTED')
    def test_quote_unchanged(self):
        self.assertEqual(normalize_citations('“[E1–E2]” [E1]',4)[0],'“[E1–E2]” [E1]')
        self.assertIn('NONEXACT_OR_UNCITED_QUOTE',self.validate('“I know nothing.” [E2].')['risks'])
        self.assertEqual(self.validate('“For I know that I have no wisdom, small or great.” [E2]')['status'],'GROUNDED_CANDIDATE')
        self.assertEqual(self.validate('“For I know that I have no wisdom, small or great.” [E1]')['status'],'REJECTED')
    def test_adjacent_verified(self):
        self.assertEqual([h['passage_id'] for h in self.h[2:]],['plato_crito__p00039','plato_crito__p00037'])
        self.assertTrue(all(h['citable'] for h in self.h))
        self.assertEqual(self.h[0]['evidence_role'],'PRIMARY');self.assertEqual(self.h[2]['evidence_role'],'ADJACENT_CONTEXT')
        self.assertEqual(self.validate('Socrates asks whether the opinions of the wise are good [E1]. Crito agrees [E3].')['status'],'GROUNDED_CANDIDATE')
    def test_tampered_neighbor(self):
        r=copy.deepcopy(self.r);r['context_neighbors'][0]['speaker']['label']='SOCRATES'
        with self.assertRaises(ValueError):prepare_evidence(r,self.docs)
    def test_tampered_excerpt(self):
        r=copy.deepcopy(self.r);r['selected'][0]['excerpt']='invented'
        with self.assertRaises(ValueError):prepare_evidence(r,self.docs)
    def test_stance(self):
        self.assertIn('INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE',self.validate('Socrates asserts that wise opinions are good [E1].')['risks'])
        self.assertIn('EXPLICIT_SPEAKER_MISMATCH_RISK',self.validate('Socrates agrees [E3].')['risks'])
    def test_length_diagnostic(self):
        t=self.validate(' '.join(['A careful explanation']*60)+' [E2].')
        self.assertEqual(t['status'],'GROUNDED_CANDIDATE');self.assertIn('EXCESSIVE_RESPONSE_LENGTH',t['diagnostics'])
    def test_generation_cap_not_length(self):self.assertEqual(self.validate('A claim [E2].',reached=True)['status'],'REJECTED')
    def test_valid_single_attempt(self):
        b,t=self.run_one(['The passage presents limited human wisdom [E2].']);self.assertEqual(b.n,1);self.assertEqual(t['status'],'GROUNDED_CANDIDATE');self.assertEqual(t['speech_text'],'The passage presents limited human wisdom.')
    def test_retry(self):
        b,t=self.run_one(['Claim [E9].','Socrates asks about wise opinions [E1].']);self.assertEqual(b.n,2);self.assertEqual(t['chosen_attempt'],2);self.assertEqual(len(t['attempts']),2)
    def test_no_loop(self):
        b,t=self.run_one(['Bad [E9].','Bad [E0].']);self.assertEqual(b.n,2);self.assertEqual(t['status'],'EVIDENCE_ONLY_FALLBACK');self.assertEqual(t['citations'],[]);self.assertEqual(len(t['retrieved_evidence_not_claim_certified']),2)
    def test_partial(self):
        r=copy.deepcopy(self.r);r['interpretation']['explicit_source_ids']=['plato_crito','plato_apology']
        b,t=self.run_one(['The passage presents limited human wisdom [E2].','Invalid [E9].'],r=r);self.assertEqual(t['status'],'PARTIAL_GROUNDED');self.assertEqual(t['chosen_attempt'],1);self.assertIn('evidence is limited',t['speech_text']);self.assertEqual(b.n,2)
    def test_no_source(self):
        r=dict(self.r,selected=[],context_neighbors=[]);b,t=self.run_one([],r=r);self.assertEqual(b.n,0);self.assertEqual(t['status'],'EVIDENCE_ONLY_FALLBACK')
    def test_inquiry_no_source(self):
        r=dict(self.r,selected=[],context_neighbors=[]);b,t=self.run_one(['No. Agreement is not required by your revised premise.'],mode='inquiry',r=r);self.assertEqual(t['status'],'INQUIRY_CANDIDATE');self.assertEqual(b.n,1)
        self.assertEqual(self.validate('Plato taught that everyone must agree.',mode='inquiry')['status'],'REJECTED')
    def test_no_raw_ids(self):self.assertEqual(self.validate('See plato_crito__p00038 and [E1].')['status'],'REJECTED')
    def test_history(self):
        b,t=self.run_one(['The passage presents limited human wisdom [E2].']);h=extend_history([],t);self.assertEqual(len(h),2);self.assertNotIn('[E2]',h[-1]['content']);self.assertEqual(choose_mode('What does Plato mean?',[]),'source')
    def test_input_budget(self):
        b=FakeBackend([],budget=1);t=run_turn(b,'system',[],'question','source',self.r,self.docs,risk);self.assertEqual(b.n,0);self.assertEqual(t['reason'],'CURRENT_TURN_INPUT_BUDGET')
    def test_audit_coverage_replay(self):
        class C:
            by_id=self.docs
            risk=staticmethod(risk)
        rows=[]
        for arm in ('S1','S3'):
            for s in json.loads((ROOT/'runtime/scenarios.json').read_text()):
                for i,u in enumerate(s['turns'],1):
                    b=FakeBackend(['A limited interpretation [E2].']);t=run_turn(b,'sys',[],u['user'],u['mode'],self.r,self.docs,risk);rows.append(dict(t,arm=arm,scenario_id=s['id'],turn_index=i))
        a=audit(C(),rows);self.assertEqual(a['paired_turns'],8);self.assertTrue(a['matched_evidence'])
        with self.assertRaises(ValueError):audit(C(),rows[:-1])
        bad=copy.deepcopy(rows);bad[0]['attempts'][0]['raw']='Tampered [E2].'
        with self.assertRaises(ValueError):audit(C(),bad)
    def test_original_risk_screen_optional(self):
        repo=os.environ.get('LEGACY_REPO')
        if not repo:self.skipTest('Set LEGACY_REPO to installed historical source tree')
        sys.path.insert(0,str(Path(repo)/'src/inference'))
        from s1_response_quality_v0_3 import inspect
        t=inspect_answer('Socrates asserts that wise opinions are good [E1].',self.h,'source',False,inspect);self.assertEqual(t['status'],'REJECTED')
        t=inspect_answer('Socrates asks whether wise opinions are good [E1]. Crito agrees [E3].',self.h,'source',False,inspect);self.assertEqual(t['status'],'GROUNDED_CANDIDATE')
        t=inspect_answer(' '.join(['A detailed explanation']*60)+' [E2].',self.h,'source',False,inspect);self.assertEqual(t['status'],'GROUNDED_CANDIDATE');self.assertIn('EXCESSIVE_RESPONSE_LENGTH',t['diagnostics'])

    def test_archived_retriever_optional(self):
        repo=os.environ.get('LEGACY_REPO')
        if not repo:self.skipTest('Set LEGACY_REPO to installed historical source tree')
        repo=Path(repo)
        for rel in ('src/inference','src/retrieval','src/corpus_structure'):
            sys.path.insert(0,str(repo/rel))
        import s1_source_aware_chat_v0_3_2 as old
        # Use a synthetic corpus, but the actual archived retriever, tokenizer-free
        # term scoring, source registry, and original response risk screen.
        import collections
        vals=[('plato_crito','Crito', ['CRITO: Do all opinions deserve attention?', 'SOCRATES: Are the opinions of the wise good?', 'CRITO: Certainly.']),('plato_apology','Apology',['I do not possess wisdom.','I examine those who claim wisdom.','The wisdom of men is worth little.'])]
        docs=[]
        for sid,work,seq in vals:
            for i,text in enumerate(seq,1):
                tf=collections.Counter(old.bm25.words(text));docs.append({'passage_id':f'{sid}__p{i:05d}','source_id':sid,'work':work,'tradition':'PLATO','text':text,'text_sha256':digest(text),'explicit_speaker':old.bm25.speaker_status(text),'term_freq':dict(tf),'length':sum(tf.values())})
        df=collections.Counter()
        for d in docs:df.update(d['term_freq'])
        index={'version':old.bm25.VERSION,'documents':docs,'passage_count':len(docs),'avg_document_length':sum(d['length'] for d in docs)/len(docs),'document_frequency':dict(df),'input_file_sha256':'fixture-only'}
        reg=old.aware.source_registry(index);cfg={'candidate_k':20,'top_k':4,'tradition':'PLATO','max_excerpt_chars':900};by_id={d['passage_id']:d for d in docs}
        q='Compare Apology and Crito on wisdom and opinions.';r=old.retrieve(index,q,[],cfg,reg)
        self.assertEqual({h['work'] for h in r['selected']},{'Apology','Crito'})
        self.assertEqual(r['selected'],old.retrieve(index,q,[],cfg,reg)['selected'])
        prim,extra=prepare_evidence(r,by_id);self.assertEqual(len(prim),4)
        refs=[]
        for work in ('Apology','Crito'):
            refs.append(next(i for i,h in enumerate(prim,1) if h['work']==work))
        answer=f'The selected texts concern wisdom and opinions [E{refs[0]}] [E{refs[1]}].'
        b=FakeBackend([answer]);t=run_turn(b,'system',[],q,'source',r,by_id,old.quality.inspect)
        self.assertEqual(t['status'],'GROUNDED_CANDIDATE');self.assertEqual(b.n,1)

if __name__=='__main__':unittest.main(verbosity=2)
