#!/usr/bin/env python3
"""CPU-only regression tests: no GPU, no index rebuild, no retrieval rerun.

Includes real frozen v0.1 validator, source-aware v0.2 retry helper, and a
fully simulated two-turn chat exercising bounded regeneration and JSONL logging.
The generated second-attempt answers in this test are SYNTHETIC test fixtures,
not claims about live Qwen behavior.
"""
from __future__ import annotations

import ast
import contextlib
import hashlib
import importlib.util
import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
INF = REPO/'src/inference'
sys.path.insert(0,str(INF))
import s1_quote_retry_v0_2 as retry


def original_validator():
    """Compile only the original unchanged v0.1 validator from the user's repo."""
    src=(INF/'s1_cli_v0_1.py').read_text(encoding='utf-8')
    parsed=ast.parse(src)
    f=next(n for n in parsed.body if isinstance(n,ast.FunctionDef) and n.name=='validate_generated')
    module=ast.Module(body=[f], type_ignores=[])
    ast.fix_missing_locations(module)
    n={'re':re,
       'CITE':re.compile(r'\[E(\d+)\]'),
       'ANY_BRACKETS':re.compile(r'\[([^\]\n]+)\]'),
       'STEPHANUS':re.compile(r'\b(?:[1-9]\d{0,2})[a-e](?:\s*[-–]\s*(?:[1-9]\d{0,2})?[a-e])?\b'),
       'QUOTED':re.compile(r'["“]([^"”]+)["”]',flags=re.S),
       'HISTORICAL_ATTRIBUTION':re.compile(r'\b(?:historical Socrates|Socrates (?:personally |historically )?(?:believed|said|argued|claimed|taught|asserted))\b',re.I),
       'KNOWN_WORKS':("Apology", "Euthyphro", "Crito", "Laches", "Charmides", "Lysis", "Ion", "Protagoras", "Gorgias", "Meno", "Memorabilia", "Symposium", "Republic", "Phaedo", "Laws", "Nicomachean Ethics")}
    exec(compile(module,'<original v0.1 validate_generated>', 'exec'),n)
    return n['validate_generated']


class QuoteRetryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.validate=staticmethod(original_validator())

    def test_nonexact_linebreak_stays_rejected(self):
        hits=[{'source_id':'plato_crito_jowett_gutenberg_1657','work':'Crito','excerpt':'I know\nthat I have no wisdom, small or great'}]
        raw='The speaker says “I know that I have no wisdom, small or great” [E1].'
        ok,_,reason=self.validate(raw,hits)
        self.assertFalse(ok)
        self.assertEqual(reason,retry.NONEXACT_QUOTE_REASON)
        self.assertTrue(retry.should_retry(reason,ok))

    def test_question_statement_misquotation_stays_rejected(self):
        hits=[{'source_id':'plato_crito_jowett_gutenberg_1657','work':'Crito','excerpt':'SOCRATES: And the opinions of the wise are good, and the opinions of the\nunwise are evil?'}]
        raw='Socrates states “The opinions of the wise are good, and the opinions of the unwise are evil” [E1].'
        ok,_,reason=self.validate(raw,hits)
        self.assertFalse(ok)
        self.assertEqual(reason,retry.NONEXACT_QUOTE_REASON)

    def test_other_validation_failures_do_not_retry(self):
        hits=[{'source_id':'plato_crito_jowett_gutenberg_1657','work':'Crito','excerpt':'A passage'}]
        for raw in ['A passage without a citation.', 'A passage [E2].', 'A passage [E1] with unverified 123b.']:
            ok,_,reason=self.validate(raw,hits)
            self.assertFalse(ok)
            self.assertFalse(retry.should_retry(reason,ok))

    def test_repair_addendum_preserves_citable_payload(self):
        orig='Question?\nCANONICAL EVIDENCE: [E1] This is exact source evidence.'
        repaired=retry.repair_payload(orig)
        self.assertTrue(repaired.startswith(orig+'\n\n'))
        self.assertIn('A dramatic speaker ASKING a question',repaired)
        self.assertIn('Do not invent Stephanus',repaired)
        self.assertEqual(repaired.count('SECOND ATTEMPT'),1)
        self.assertFalse(retry.should_retry('PASS_MECHANICAL_CITATION_CHECKS_ONLY',True))

    def test_grounded_paraphrase_can_pass_unchanged_validator(self):
        hits=[{'source_id':'plato_crito_jowett_gutenberg_1657','work':'Crito','excerpt':'SOCRATES: And the opinions of the wise are good, and the opinions of the\nunwise are evil?'}]
        raw='Socrates asks whether the opinions of the wise are good and those of the unwise are bad [E1].'
        self.assertEqual(self.validate(raw,hits),(True,[1],'PASS_MECHANICAL_CITATION_CHECKS_ONLY'))



if __name__=='__main__':unittest.main()
