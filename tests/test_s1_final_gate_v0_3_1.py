#!/usr/bin/env python3
"""CPU-only S1 v0.3.1 checks. Never loads Qwen or changes any index."""
from __future__ import annotations

import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
INFERENCE = ROOT / "src" / "inference"
EVAL = ROOT / "src" / "evaluation"

# Safe to import these lightweight pure functions. No Qwen loading.
sys.path.insert(0, str(INFERENCE))
from s1_quote_retry_v0_2 import VERSION as QUOTE_VERSION
import s1_response_quality_v0_3 as quality
import s1_quality_retry_v0_3_1 as retry


class FinalGateRegressionTests(unittest.TestCase):
    def test_quality_retry_is_stricter_but_retains_previous_directives(self):
        text = retry.revision_payload("USER QUESTION\n[E1] Verified excerpt", ["INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE"], True)
        self.assertIn("SECOND ATTEMPT", text)   # original v0.2 quote-retry constraint retained
        self.assertIn("NEVER output quote marks anywhere", text)
        self.assertIn("speech act faithfully", text)
        self.assertIn("not that the speaker asserts or endorses", text)
        self.assertIn("[E1] Verified excerpt", text)
        self.assertIn("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE", text)

    def test_retry_requires_real_quality_risk(self):
        with self.assertRaises(ValueError):
            retry.revision_payload("[E1]", [], False)
        with self.assertRaises(ValueError):
            retry.revision_payload("", ["EXCESSIVE_RESPONSE_LENGTH"], False)

    def test_frozen_risk_gate_flags_real_stance_issue(self):
        passage = {"speaker":{"status":"EXPLICIT_PASSAGE_LABEL", "label":"SOCRATES"},
                   "excerpt":"SOCRATES: And does the wise person's opinion matter?"}
        answer = "Socrates states that the wise person's opinion matters. [E1]"
        self.assertIn("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE", quality.inspect(answer, [passage], False))

    def test_runtime_and_audit_are_separately_versioned(self):
        runtime=(INFERENCE/"s1_source_aware_chat_v0_3_1.py").read_text()
        audit=(EVAL/"s1_final_gate_audit_v0_3_1.py").read_text()
        self.assertIn('VERSION = "S1_SOURCE_AWARE_FINAL_GATE_CHAT_V0_3_1"',runtime)
        self.assertIn('VERSION = "S1_FINAL_GATE_AUDIT_V0_3_1"',audit)
        self.assertIn('RESULTS_REL = "results/s1/source_aware_phase1_v0_3_1"',runtime)
        self.assertIn('PREVIOUS_GATE_V03_SHA256',runtime)
        self.assertIn('"quality_retry_code_sha256"',runtime)
        self.assertIn('"quality_retry_code_sha256"',audit)
        self.assertIn('"src/inference/s1_source_aware_chat_v0_3_1.py"',audit)

    def _load_audit_with_stubbed_gate(self):
        # Isolate the auditor's deterministic accounting from SOL's HF/model runtime.
        fake_gate=types.ModuleType("s1_source_aware_chat_v0_3_1")
        fake_gate.v01=types.SimpleNamespace(validate_generated=lambda raw,hits:(True,[1],"PASS_MECHANICAL_CITATION_CHECKS_ONLY"))
        fake_original=types.ModuleType("s1_source_aware_phase1_audit_v0_1")
        mods={"s1_source_aware_chat_v0_3_1":fake_gate,
              "s1_source_aware_phase1_audit_v0_1":fake_original}
        with patch.dict(sys.modules,mods):
            spec=importlib.util.spec_from_file_location("audit_under_test_v031",EVAL/"s1_final_gate_audit_v0_3_1.py")
            module=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        return module

    def test_rejected_final_attempt_suppresses_public_citations_without_integrity_false_positive(self):
        audit=self._load_audit_with_stubbed_gate()
        source={"passage_id":"synthetic_p001", "source_id":"synthetic", "work":"Example",
                "speaker":{"status":"EXPLICIT_PASSAGE_LABEL","label":"SOCRATES"},
                "excerpt":"SOCRATES: Is courage the absence of fear?"}
        raw="Socrates states that courage is the absence of fear. [E1]"
        self.assertIn("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE",quality.inspect(raw,[source],False))
        attempt=dict(raw_model_answer=raw,accepted=False,citation_accepted=True,
                     quality_accepted=False,quality_risk_flags=quality.inspect(raw,[source],False),
                     quality_gate_status="BLOCKED", retry_reason="ORIGINAL",
                     verified_citation_indices=[1],citation_validation="PASS_MECHANICAL_CITATION_CHECKS_ONLY",
                     input_tokens=150,generated_tokens=25,generation_reached_limit=False,
                     actual_model_prompt_sha256="a"*64)
        turn=dict(turn_index=1,retrieval_status="MATCH", generation_attempts=[attempt],
                  quote_retry_policy=QUOTE_VERSION,quality_guard_version=quality.VERSION,
                  quality_retry_directive=retry.VERSION,quote_retry_count=0,quality_retry_count=0,
                  retrieved_passages=[source],accepted_answer=None,verified_citation_indices=[],
                  **{k:attempt[k] for k in ('raw_model_answer','citation_validation',
                       'actual_model_prompt_sha256','generated_tokens','input_tokens',
                       'generation_reached_limit','quality_gate_status','quality_risk_flags')})
        errors=audit.check_attempts(turn,384)
        self.assertNotIn("Turn 1: selected verified_citation_indices differs from final attempt",errors)
        self.assertEqual(errors,["Turn 1: no final citation-and-quality accepted answer"])

    def test_accepted_attempt_retains_real_citations(self):
        audit=self._load_audit_with_stubbed_gate()
        source={"excerpt":"Socrates asks whether courage is wise.","speaker":{"status":"EXPLICIT_PASSAGE_LABEL","label":"SOCRATES"}}
        raw="Socrates asks whether courage requires wisdom. [E1]"
        self.assertEqual(quality.inspect(raw,[source],False),[])
        attempt=dict(raw_model_answer=raw,accepted=True,citation_accepted=True,
                     quality_accepted=True,quality_risk_flags=[],quality_gate_status="PASS_RISK_SCREEN_HUMAN_REVIEW_REQUIRED",
                     retry_reason="ORIGINAL",verified_citation_indices=[1],
                     citation_validation="PASS_MECHANICAL_CITATION_CHECKS_ONLY",
                     input_tokens=130,generated_tokens=20,generation_reached_limit=False,
                     actual_model_prompt_sha256="b"*64)
        turn=dict(turn_index=1,retrieval_status="MATCH",generation_attempts=[attempt],
                  quote_retry_policy=QUOTE_VERSION,quality_guard_version=quality.VERSION,
                  quality_retry_directive=retry.VERSION,quote_retry_count=0,quality_retry_count=0,
                  retrieved_passages=[source],accepted_answer=raw,verified_citation_indices=[1],
                  **{k:attempt[k] for k in ('raw_model_answer','citation_validation',
                       'actual_model_prompt_sha256','generated_tokens','input_tokens',
                       'generation_reached_limit','quality_gate_status','quality_risk_flags')})
        self.assertEqual(audit.check_attempts(turn,384),[])


if __name__ == '__main__':
    unittest.main()
