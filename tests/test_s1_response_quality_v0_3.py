#!/usr/bin/env python3
"""CPU-only policy and failure-reproduction tests (not Qwen accuracy tests)."""
import json
import unittest
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src/inference'))
import s1_response_quality_v0_3 as guard

class QualityScreenTests(unittest.TestCase):
    def setUp(self):
        self.crito={'speaker':{'status':'EXPLICIT_PASSAGE_LABEL','label':'SOCRATES'},
                    'excerpt':'SOCRATES: And the opinions of the wise are good, and the opinions of the unwise are evil?',
                    'work':'Crito'}
        self.apology={'speaker':{'status':'UNVERIFIED_OR_MULTIPLE','label':None},
                      'excerpt':'This kind of wisdom is within reach of men. But human wisdom is worth little or nothing.',
                      'work':'Apology'}

    def test_question_not_assertion(self):
        answer='Socrates asks whether the wise have good opinions, without endorsing an answer [E1]. What is your view?'
        self.assertEqual(guard.inspect(answer,[self.crito],False),[])

    def test_question_to_assertion_detected(self):
        answer='In Crito Socrates states that the opinions of the wise are good [E1].'
        self.assertIn('INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE',guard.inspect(answer,[self.crito],False))

    def test_overgeneralization_detected(self):
        answer='The speaker concludes that no human being possesses real wisdom [E1].'
        self.assertIn('UNSUPPORTED_UNIVERSAL_LANGUAGE_RISK',guard.inspect(answer,[self.apology],False))

    def test_does_not_assume_unverified_speaker(self):
        answer='Socrates asks whether people know what they know [E1].'
        self.assertNotIn('INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE',guard.inspect(answer,[self.apology],False))

    def test_truncation_and_unfinished_tail(self):
        answer='The source might imply that Socrates asks whether the view is true [E1], or does he'
        result=guard.inspect(answer,[self.crito],True)
        self.assertIn('GENERATION_LIMIT_REACHED',result)
        self.assertIn('UNFINISHED_ANSWER_TAIL',result)

    def test_prior_failure_patterns_detected_without_live_trace(self):
        # Static regression fixtures representing the two observed live
        # failure patterns. These run identically on SOL and on the Mac.
        first=("He believes no human being has real wisdom, although the "
               "source calls men's wisdom worth little or nothing [E1].")
        first_hits=[{'excerpt':"men's wisdom is worth little or nothing", 'speaker':
                     {'status':'UNVERIFIED_OR_MULTIPLE','label':None}}]
        second=("In Crito Socrates states that the opinions of the wise are good [E1]. "
                "This connects to a broader question, or does he")
        first_flags=guard.inspect(first,first_hits,False)
        second_flags=guard.inspect(second,[self.crito],True)
        self.assertIn('UNSUPPORTED_UNIVERSAL_LANGUAGE_RISK',first_flags)
        self.assertIn('INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE',second_flags)
        self.assertIn('GENERATION_LIMIT_REACHED',second_flags)
        self.assertIn('UNFINISHED_ANSWER_TAIL',second_flags)

    def test_last_resort_prompt_preserves_source_payload(self):
        orig='QUESTION: why? EVIDENCE: Crito asks whether... [E1]'
        # import old quote retry from SOL repository; only local path for tests
        out=guard.revision_payload(orig,['GENERATION_LIMIT_REACHED'],False)
        self.assertTrue(out.startswith(orig+'\n\n'))
        self.assertIn('unchanged output-token limit',out)
        self.assertIn('a question being tested',out)
        self.assertIn('Risk flags to address',out)
        with_quote=guard.revision_payload(orig,['UNSUPPORTED_UNIVERSAL_LANGUAGE_RISK'],True)
        self.assertIn('SECOND ATTEMPT',with_quote)

if __name__=='__main__': unittest.main()
