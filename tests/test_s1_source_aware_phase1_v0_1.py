"""Hermetic regression tests of Phase 1 retrieval; do not need SOL or Qwen."""
import collections
import copy
import hashlib
import json
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
# For local self-contained build smoke tests, fall back to bundled previously
# inspected retrieval reference code copied only into a temporary test fixture.
sys.path.insert(0,str(REPO/'src'/'retrieval'))
import s1_canonical_bm25_v0_1 as base
import s1_bm25_reranker_v0_2 as legacy
import s1_source_aware_bm25_v0_1 as aware


def fixture():
    vals=[
      ('plato_apology_jowett_gutenberg_1656','Apology','PLATO',[
        'SOCRATES: No one is wise merely because others believe him knowledgeable.',
        'SOCRATES: I do not claim wisdom. I know that I am ignorant.',
        'SOCRATES: I examine those who pretend to possess knowledge.']),
      ('plato_crito_jowett_gutenberg_1657','Crito','PLATO',[
        'CRITO: The opinion of the many can harm us and our friends.',
        'SOCRATES: We should trust knowledgeable judgment about justice, not popularity.',
        'SOCRATES: We ought never to return injustice for injustice.']),
      ('plato_meno_jowett_gutenberg_1643','Meno','PLATO',[
        'SOCRATES: Is virtue teachable, or is it knowledge?',
        'MENO: I want to know whether virtue can be taught.']),
      ('plato_gorgias_jowett_gutenberg_1672','Gorgias','PLATO',[
        'SOCRATES: I claim knowledge wisdom and the opinion of the many in justice.',
        'SOCRATES: Rhetoric persuades rather than teaches knowledge.']),
      ('plato_laches_jowett_gutenberg_1584','Laches','PLATO',[
        'NICIAS: Courage is knowledge of fearful and hopeful things.',
        'SOCRATES: Is endurance always courage?']),
      ('plato_euthyphro_jowett_gutenberg_1642','Euthyphro','PLATO',[
        'SOCRATES: Is what is pious loved because it is pious?']),
      ('plato_charmides_jowett_gutenberg_1580','Charmides','PLATO',[
        'SOCRATES: Temperance might be knowledge of oneself.']),
      ('plato_protagoras_jowett_gutenberg_1591','Protagoras','PLATO',[
        'PROTAGORAS: Courage differs from wisdom.']),
      ('plato_lysis_jowett_gutenberg_1579','Lysis','PLATO',[
        'SOCRATES: What does friendship mean?'])
    ]
    docs=[]
    for sid,work,tradition,texts in vals:
        for n,txt in enumerate(texts,1):
            terms=collections.Counter(base.words(txt))
            docs.append({'passage_id':f'{sid}__p{n:05d}','source_id':sid,'work':work,
                         'tradition':tradition,'text':txt,'text_sha256':hashlib.sha256(txt.encode()).hexdigest(),
                         'explicit_speaker':base.speaker_status(txt),'term_freq':dict(terms),'length':sum(terms.values())})
    df=collections.Counter()
    for d in docs:df.update(d['term_freq'])
    return {'version':base.VERSION,'documents':docs,'passage_count':len(docs),
            'avg_document_length':sum(d['length'] for d in docs)/len(docs),
            'document_frequency':dict(df),'input_file_sha256':'fixture-only'}


class SourceAwareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx=fixture()
        cls.registry=aware.source_registry(cls.idx)

    def get(self, q, **kwargs):
        return aware.retrieve(self.idx,q,self.registry,**kwargs)

    def test_registry_derived_and_fingerprint_stable(self):
        r=self.registry
        self.assertEqual(r['source_count'],9)
        self.assertEqual(r['registry_sha256'],aware.source_registry(copy.deepcopy(self.idx))['registry_sha256'])
        self.assertIn('Apology',[x['work'] for x in r['sources']])

    def test_apology_explicit(self):
        r=self.get('In Apology, what does Socrates claim about wisdom?')
        self.assertEqual(r['interpretation']['decision'],'EXPLICIT_SINGLE')
        self.assertTrue(r['evidence_complete'])
        self.assertTrue(all(h['work']=='Apology' for h in r['selected']))
        self.assertEqual(r['mode'],aware.MODE)

    def test_crito_explicit_no_hardcoded_apology_special_case(self):
        r=self.get('In Crito, why does Socrates reject the opinion of the many?')
        self.assertTrue(r['selected'])
        self.assertTrue(all(h['work']=='Crito' for h in r['selected']))

    def test_multi_work_comparison_balanced_and_deterministic(self):
        question='Compare Apology and Crito on wisdom and the opinion of the many.'
        a=self.get(question)
        b=self.get(question)
        self.assertEqual(a['candidate_pool'],b['candidate_pool'])
        self.assertEqual(a['interpretation']['decision'],'EXPLICIT_COMPARISON')
        self.assertEqual({h['work'] for h in a['selected']}, {'Apology','Crito'})
        self.assertEqual(a['diagnostics']['selection_policy'],'round_robin_by_source')
        self.assertEqual(len(a['candidate_pool']),min(20,len(a['candidate_pool'])))

    def test_comparative_in_both(self):
        a=self.get('In Apology and Meno, what does Socrates argue about knowledge?')
        self.assertEqual({h['work'] for h in a['selected']},{'Apology','Meno'})

    def test_unscoped_exact_equivalence(self):
        q='What is courage and knowledge?'
        r=self.get(q)
        legacyhits=legacy.candidate_pool(self.idx,q,candidate_k=20)
        self.assertEqual(r['mode'],aware.LEGACY_MODE)
        self.assertEqual(r['candidate_pool'],legacyhits)
        self.assertEqual(r['selected'],legacyhits[:4])

    def test_character_reference_not_forced_to_work(self):
        r=self.get('Does Socrates agree with Crito?')
        self.assertEqual(r['interpretation']['decision'],'UNSCOPED_AMBIGUOUS_REFERENCE')
        self.assertEqual(r['interpretation']['explicit_source_ids'],[])
        self.assertEqual(r['mode'],aware.LEGACY_MODE)

    def test_possessive_character_not_mistaken_for_second_dialogue(self):
        r=self.get("In Apology, does Socrates compare Crito's argument with his own?")
        self.assertEqual(r['interpretation']['decision'],'EXPLICIT_SINGLE')
        self.assertEqual({h['work'] for h in r['selected']},{'Apology'})

    def test_no_substring_collision(self):
        r=aware.interpret_query('What is the opinion of the many?',self.registry)
        self.assertEqual(r['decision'],'UNSCOPED')

    def test_unknown_source_does_not_fabricate_results(self):
        r=self.get('In Apology, xyzzypropositiondoesnotexist')
        self.assertFalse(r['evidence_complete'])
        self.assertEqual(r['selected'],[])
        self.assertEqual(r['diagnostics']['missing_requested_source_ids'],r['interpretation']['explicit_source_ids'])

    def test_inherit_previous_explicit_source_only_for_anaphora(self):
        r=self.get('Why does he say that?',previous_user_question='In Crito, why reject popular opinion?')
        self.assertEqual(r['interpretation']['decision'],'CONTEXT_INHERITED_SOURCE')
        self.assertTrue(all(h['work']=='Crito' for h in r['selected']))
        r2=self.get('What is courage?',previous_user_question='In Crito, what is justice?')
        self.assertFalse(r2['interpretation']['scope_applied'])

    def test_new_explicit_source_overrides_previous(self):
        r=self.get('In Apology, what is wisdom?',previous_user_question='In Crito, what is justice?')
        self.assertEqual({h['work'] for h in r['selected']},{'Apology'})

    def test_neighbors_exact_and_not_citable(self):
        r=self.get('In Crito, why does Socrates reject popular opinion?')
        ids={h['passage_id'] for h in r['selected']}
        for n in r['context_neighbors']:
            self.assertFalse(n['citable'])
            self.assertNotIn(n['passage_id'],ids)
            d=next(d for d in self.idx['documents'] if d['passage_id']==n['passage_id'])
            self.assertEqual(d['text'][n['start_char']:n['end_char']],n['excerpt'])
            self.assertEqual(n['speaker'],d['explicit_speaker'])

    def test_original_index_unchanged_in_memory(self):
        before=aware.sha_json(self.idx)
        self.get('Compare Apology and Crito on the opinion of the many.')
        self.assertEqual(aware.sha_json(self.idx),before)

    def test_alias_validation_and_collisions_fail_open(self):
        aliases={'version':aware.VERSION,'aliases':[{'source_id':'plato_apology_jowett_gutenberg_1656','alias':'Defense'}]}
        reg=aware.source_registry(self.idx,aliases)
        self.assertEqual(aware.interpret_query('In Defense, what is wisdom?',reg)['decision'],'EXPLICIT_SINGLE')
        bad={'version':aware.VERSION,'aliases':[{'source_id':'UNKNOWN','alias':'Defense'}]}
        with self.assertRaises(ValueError):aware.source_registry(self.idx,bad)

    def test_duplicate_title_ambiguity_does_not_choose_author(self):
        new=copy.deepcopy(self.idx)
        d=copy.deepcopy(next(x for x in new['documents'] if x['work']=='Apology'))
        d['source_id']='xenophon_apology_other';d['tradition']='XENOPHON';d['passage_id']='xenophon_apology_other__p00001'
        new['documents'].append(d)
        reg=aware.source_registry(new)
        interpretation=aware.interpret_query('In Apology, what is wisdom?',reg)
        self.assertTrue(interpretation['needs_clarification'])
        self.assertFalse(interpretation['scope_applied'])
        self.assertEqual(interpretation['decision'],'AMBIGUOUS_SOURCE_IDENTITY')
        qualified=aware.interpret_query("In Plato's Apology, what is wisdom?",reg)
        self.assertEqual(qualified['decision'],'EXPLICIT_SINGLE')
        self.assertEqual(qualified['explicit_source_ids'],['plato_apology_jowett_gutenberg_1656'])

    def test_stopwords_not_changed(self):
        self.assertNotIn('not',base.words('Not all wisdom is knowledge.'))
        self.assertEqual(base.words('Wisdom is not wisdom.'),base.words('Wisdom is wisdom.'))

if __name__=='__main__':unittest.main()
