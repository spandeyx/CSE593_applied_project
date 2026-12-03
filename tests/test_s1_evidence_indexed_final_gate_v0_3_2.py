#!/usr/bin/env python3
"""Offline regression: v0.3.2 instructions target demonstrated stance failures.

Run against installed baseline source on SOL; never load Qwen or run retrieval.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1] / "src" / "inference"
sys.path.insert(0, str(HERE))
import s1_quality_retry_v0_3_2 as retry
import s1_response_quality_v0_3 as quality

QUESTION_CITED = {"work": "Dialog A", "speaker": {"status": "EXPLICIT_PASSAGE_LABEL", "label": "THEON"},
                  "excerpt": "THEON: Are all opinions of the wise correct?"}
MIXED_QUESTION = {"work": "Dialog B", "speaker": {"status": "UNVERIFIED_OR_MULTIPLE", "label": None},
                  "excerpt": "Are we justified in trusting the experts?"}
DECLARATIVE = {"work": "Dialog C", "speaker": {"status": "EXPLICIT_PASSAGE_LABEL", "label": "SOCRATES"},
               "excerpt": "SOCRATES: The question concerns courage."}
BASE = "USER QUESTION (ordinary dialogue input):\nCompare the works.\n\nCANONICAL EVIDENCE:\n[E1] Dialog A: THEON: Are all opinions of the wise correct?"


class EvidenceIndexedRetryTests(unittest.TestCase):
    def test_detects_uploaded_failure_pattern(self):
        ans = "In Dialog A, THEON states the opinions of the wise are correct [E1]."
        self.assertIn("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE", quality.inspect(ans,[QUESTION_CITED],False))

    def test_safe_question_form_clears_existing_risk(self):
        ans = "In Dialog A, THEON asks whether the wise are always correct [E1]."
        self.assertNotIn("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE", quality.inspect(ans,[QUESTION_CITED],False))

    def test_retry_is_source_agnostic_and_marker_specific(self):
        p = retry.revision_payload(BASE, ["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"],False,[QUESTION_CITED, DECLARATIVE])
        self.assertIn("[E1], work=Dialog A", p)
        self.assertIn("THEON asks whether",p)
        self.assertNotIn("[E2], work=Dialog C",p)
        self.assertIn("One might ask",p)

    def test_unverified_speaker_not_invented(self):
        p=retry.revision_payload(BASE,["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"],False,[MIXED_QUESTION])
        self.assertIn("unverified or mixed",p)
        self.assertIn("The passage asks whether",p)
        self.assertNotIn("Socrates asks whether",p)

    def test_editorial_tail_preserves_speech_act_cue(self):
        p = dict(QUESTION_CITED, excerpt="THEON: Are the wise trustworthy? (editorial note.)")
        text=retry.revision_payload(BASE,["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"],False,[p])
        self.assertIn("[E1], work=Dialog A", text)

    def test_actual_v031_critique_is_risk_flagged(self):
        q={"work":"Crito", "speaker":{"status":"EXPLICIT_PASSAGE_LABEL","label":"SOCRATES"},
           "excerpt":"SOCRATES: And the opinions of the wise are good, and the opinions of the unwise are evil?"}
        failed="In Crito, Socrates states that the opinions of the wise are good [E1]."
        good="In Crito, Socrates asks whether the opinions of the wise are good [E1]."
        self.assertIn("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE",quality.inspect(failed,[q],False))
        self.assertNotIn("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE",quality.inspect(good,[q],False))
        prompt=retry.revision_payload(BASE,["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"],False,[q])
        self.assertIn("SOCRATES asks whether",prompt)

    def test_original_payload_is_unchanged(self):
        before=BASE
        p=retry.revision_payload(before,["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"],False,[QUESTION_CITED])
        self.assertTrue(p.startswith(before))
        self.assertEqual(BASE,before)

    def test_fail_closed_invalid_retry(self):
        for risks, selected in [([], [QUESTION_CITED]), (["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"], []),
                                (["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"], ["invalid"])]:
            with self.subTest(risks=risks,selected=selected):
                with self.assertRaises(ValueError):
                    retry.revision_payload(BASE, risks, False, selected)

    def test_bounded_repeatability(self):
        a=retry.revision_payload(BASE,["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"],False,[QUESTION_CITED])
        b=retry.revision_payload(BASE,["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"],False,[QUESTION_CITED])
        self.assertEqual(a,b)
        self.assertEqual(a.count("[E1], work=Dialog A"),1)

    def test_guard_remains_versioned_v03(self):
        self.assertEqual(quality.VERSION,"S1_RESPONSE_QUALITY_RISK_SCREEN_V0_3")

if __name__=='__main__': unittest.main()
