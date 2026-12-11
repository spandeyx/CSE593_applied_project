"""Sources mode v2 (avatar_demo/sources_v2): each module alone, then on the frozen index and turn loop.

The checker models are not loaded here: a scripted checker stands in for them (their outputs are
checked against the authors' code in the I-1 instruments). The dense model is replaced by a small
deterministic embedder where a test needs the dense ranking.
"""

from __future__ import annotations

import functools
import hashlib
import json
import re
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest import mock

import numpy as np
from fakes import FakeBackend

from avatar_demo.config import DemoConfig
from avatar_demo.grounded import load_frozen_modules
from avatar_demo.sources_v2 import evidence as evidence_mod
from avatar_demo.sources_v2 import fusion, lexical, models, retrieval, rewrite, support, tags, windows

CFG = DemoConfig()
core, runtime, v11 = load_frozen_modules(CFG.repo_root)
SNAPSHOT = CFG.hf_cache / core.SPEC["snapshot_rel"]
HAS_SNAPSHOT = (SNAPSHOT / "config.json").is_file() and (SNAPSHOT / "tokenizer_config.json").is_file()
APOLOGY = "In the Apology, why does Socrates say he is wiser than others?"


@functools.cache
def frozen_context():
    class S1Context(runtime.Context):  # type: ignore[name-defined]
        def verify_adapter(self) -> None:
            """S1 uses no adapter."""

    return S1Context(str(CFG.repo_root), str(CFG.hf_cache))


# ---------------------------------------------------------------- doubles
class ScriptedChecker:
    """Support probability by claim text (`table`); 0.9 for any other claim."""

    model_id = models.FACTCG
    name = "scripted"
    table: ClassVar[dict[str, float]] = {}
    calls: ClassVar[list[list[tuple[str, str]]]] = []

    def __init__(self, hf_cache=None, device="cpu", full_check=False):
        pass

    def score(self, pairs):
        ScriptedChecker.calls.append(list(pairs))
        return [self.table.get(c, 0.9) for _, c in pairs]


class HashEmbedder:
    """Bag of hashed words, unit length: deterministic and fast."""

    def encode(self, texts, query=False):
        out = np.zeros((len(texts), 64), dtype=np.float32)
        for i, t in enumerate(texts):
            for w in re.findall(r"[a-z]+", t.lower()):
                out[i, int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
        norms = np.linalg.norm(out, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        return out / norms


class ScriptedRewriter:
    def __init__(self, query="What does Socrates say about the laws of Athens?"):
        self.query = query
        self.calls: list[tuple[str, list[str]]] = []

    def __call__(self, question, previous):
        self.calls.append((question, list(previous)))
        return {"query": self.query, "raw": str(self.query), "previous": list(previous)}


# ---------------------------------------------------------------- tags
class TagsTests(unittest.TestCase):
    def test_acts(self):
        cases = {
            "SOCRATES: And is not ignorance the having of a false opinion?": tags.QUESTION,
            "SOCRATES: Very good. And is courage a part of virtue?": tags.STATEMENT_THEN_QUESTION,
            'SOCRATES: He said, "So it is." And do you agree?': tags.STATEMENT_THEN_QUESTION,
            "Why not? he said.": tags.QUESTION,
            "What is that? said Critias.": tags.QUESTION,
            "BOY: Yes.": tags.ASSENT,
            "CRITO: Very true, Socrates.": tags.ASSENT,
            "He assented.": tags.ASSENT,
            "MENO: No doubt.": tags.ASSENT,
            "MENO: No, indeed.": tags.DENIAL,
            "Certainly not.": tags.DENIAL,
            "Clearly not.": tags.DENIAL,
            "Of course not, Socrates.": tags.DENIAL,
            "I suppose not.": tags.DENIAL,
            "It is not.": tags.DENIAL,
            "By no means.": tags.DENIAL,
            "I do not think so, he said.": tags.DENIAL,
            "I do not understand.": tags.STATEMENT,
            "Never mind, Socrates, you shall argue with him.": tags.STATEMENT,
            "Indeed, Socrates, I cannot say that I understand myself.": tags.STATEMENT,
            "Yes, he is saying something, but it is not true.": tags.STATEMENT,
            "EUTHYPHRO: My father.": tags.STATEMENT,
            "Yes, and I say that the just man is the happiest of all men, as I have shown.": tags.STATEMENT,
            "": tags.STATEMENT,
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(tags.act(text), expected)

    def test_sentence_split_does_not_need_a_closing_mark(self):
        # A closing quotation mark or bracket after the full stop is allowed, not required.
        self.assertEqual(tags.sentences("A. B? C!"), ["A.", "B?", "C!"])
        self.assertEqual(tags.sentences('He said "no." Then he left.'), ['He said "no."', "Then he left."])
        self.assertEqual(tags.sentences("(As he said.) Then."), ["(As he said.)", "Then."])

    def test_label_and_body(self):
        self.assertEqual(tags.body("SOCRATES:  Well,\n  then."), "Well, then.")
        self.assertEqual(tags.body("Well, then."), "Well, then.")
        self.assertTrue(tags.is_question('Is it so?"'))

    def test_guide_names_every_act(self):
        for a in tags.ACTS:
            self.assertIn(a, tags.GUIDE)


# ---------------------------------------------------------------- windows, BM25, fusion
def doc(source, n, text, work="Crito"):
    return {"passage_id": f"{source}__p{n:05d}", "source_id": source, "work": work, "text": text}


class WindowsTests(unittest.TestCase):
    def test_position_and_neighbour(self):
        self.assertEqual(windows.position("plato_crito_x__p00012"), ("plato_crito_x", 12))
        self.assertEqual(windows.neighbour("plato_crito_x__p00012", -2), "plato_crito_x__p00010")
        with self.assertRaises(ValueError):
            windows.position("crito-12")

    def test_cuts_keep_whole_words_on_the_far_side(self):
        text = "one two three four five"
        self.assertEqual(windows.cut_end(text, 10), "four five")
        self.assertEqual(windows.cut_start(text, 10), "one two")
        self.assertEqual(windows.cut_end("short", 10), "short")
        self.assertEqual(windows.cut_start("a  b\n c", 10), "a b c")

    def test_windows_stay_in_their_source(self):
        docs = [doc("a", n, f"turn a{n}") for n in (1, 2, 3, 4)] + [doc("b", 5, "turn b5", "Meno")]
        ws = {w.anchor: w for w in windows.build_windows(docs)}
        self.assertEqual(ws["a__p00001"].members, ("a__p00001", "a__p00002"))
        self.assertEqual(ws["a__p00003"].members, ("a__p00001", "a__p00002", "a__p00003", "a__p00004"))
        self.assertEqual(ws["a__p00004"].members, ("a__p00002", "a__p00003", "a__p00004"))
        self.assertEqual(ws["b__p00005"].members, ("b__p00005",))
        self.assertEqual(ws["a__p00003"].text, "Crito.\nturn a1\nturn a2\nturn a3\nturn a4")
        self.assertEqual(ws["b__p00005"].text, "Meno.\nturn b5")

    def test_neighbours_are_cut_the_anchor_is_whole(self):
        long = " ".join(f"w{i}" for i in range(200))
        docs = [doc("a", 1, long), doc("a", 2, long), doc("a", 3, long)]
        w = windows.build_windows(docs, neighbour_chars=20)[1]
        before, anchor, after = w.text.split("\n")[1:]
        self.assertTrue(long.endswith(before) and len(before) <= 20)
        self.assertEqual(anchor, long)
        self.assertTrue(long.startswith(after) and len(after) <= 20)


class LexicalTests(unittest.TestCase):
    def test_formula(self):
        idx = lexical.BM25(["a", "b", "c"], ["x y", "x x z", "q"], str.split)
        n, avg = 3, (2 + 3 + 1) / 3
        idf = np.log(1 + (n - 2 + 0.5) / (2 + 0.5))
        expect_b = idf * 2 * 2.2 / (2 + 1.2 * (0.25 + 0.75 * 3 / avg))
        expect_a = idf * 1 * 2.2 / (1 + 1.2 * (0.25 + 0.75 * 2 / avg))
        got = idx.rank("x", 10)
        self.assertEqual([k for k, _ in got], ["b", "a"])
        self.assertAlmostEqual(got[0][1], expect_b)
        self.assertAlmostEqual(got[1][1], expect_a)

    def test_allowed_keeps_the_statistics(self):
        idx = lexical.BM25(["a", "b"], ["x", "x y"], str.split)
        alone = lexical.BM25(["b"], ["x y"], str.split)
        self.assertEqual([k for k, _ in idx.rank("x y", 5, allowed={"b"})], ["b"])
        self.assertNotAlmostEqual(idx.rank("x y", 5, allowed={"b"})[0][1], alone.rank("x y", 5)[0][1])

    def test_ties_by_key_and_no_zero_scores(self):
        idx = lexical.BM25(["b", "a", "c"], ["x", "x", "y"], str.split)
        self.assertEqual([k for k, _ in idx.rank("x", 10)], ["a", "b"])
        with self.assertRaises(ValueError):
            lexical.BM25(["a", "a"], ["x", "y"], str.split)


class FusionTests(unittest.TestCase):
    def test_rrf(self):
        fused = dict(fusion.rrf([["a", "b"], ["b", "c"]], k=60))
        self.assertAlmostEqual(fused["a"], 1 / 61)
        self.assertAlmostEqual(fused["b"], 1 / 62 + 1 / 61)
        self.assertAlmostEqual(fused["c"], 1 / 62)
        self.assertEqual([k for k, _ in fusion.rrf([["a", "b"], ["b", "c"]])], ["b", "a", "c"])

    def test_ties_by_best_rank_then_key(self):
        self.assertEqual([k for k, _ in fusion.rrf([["c", "a"], ["a", "c"]])], ["a", "c"])
        self.assertEqual([k for k, _ in fusion.rrf([["x"], ["y"]])], ["x", "y"])
        with self.assertRaises(ValueError):
            fusion.rrf([["a", "a"]])
        with self.assertRaises(ValueError):
            fusion.rrf([["a"]], k=0)

    def test_one_list_keeps_its_order(self):
        ranking = ["d", "a", "c", "b"]
        self.assertEqual([k for k, _ in fusion.rrf([ranking])], ranking)


# ---------------------------------------------------------------- support check
def index_of(*docs):
    return {d["passage_id"]: d for d in docs}


def cited(d, excerpt=None):
    return {**d, "excerpt": excerpt if excerpt is not None else d["text"]}


class SentenceTests(unittest.TestCase):
    def test_markers_after_the_full_stop_stay_with_their_sentence(self):
        s = support.split_sentences("Courage is a virtue. [E1] It is not fear [E2]. Is it knowledge?")
        self.assertEqual([x.text for x in s], ["Courage is a virtue. [E1]", "It is not fear [E2].", "Is it knowledge?"])
        self.assertEqual([x.refs for x in s], [(1,), (2,), ()])
        self.assertEqual(s[0].claim, "Courage is a virtue.")
        self.assertEqual(s[1].claim, "It is not fear.")
        self.assertTrue(s[2].is_question)

    def test_split_without_closing_marks_and_at_line_breaks(self):
        s = support.split_sentences('He says "I know nothing." He means it [E1]!\nSecond line [E2]')
        self.assertEqual([x.text for x in s], ['He says "I know nothing."', "He means it [E1]!", "Second line [E2]"])

    def test_spans_point_into_the_answer(self):
        answer = "One [E1].  Two [E2].\n\nThree."
        for s in support.split_sentences(answer):
            self.assertEqual(answer[s.start : s.end], s.text)

    def test_claims(self):
        s = support.split_sentences(
            "LIMITED EVIDENCE: He asks a question [E1]. Is it so [E2]? No marker here. Bad marker [E9]. Two [E1][E2]."
        )
        got = support.claims(s, n_hits=2)
        self.assertEqual([c.claim for c in got], ["He asks a question.", "Two."])
        self.assertEqual(got[1].refs, (1, 2))

    def test_marker_only_line_is_not_a_claim(self):
        # the three empty claims of the I-1 labelled set: a closing line of markers alone
        answer = "Knowledge is recalled from within [E1].  \n\n[E1] [E7] [E2]"
        s = support.split_sentences(answer)
        self.assertEqual([x.text for x in s], ["Knowledge is recalled from within [E1].", "[E1] [E7] [E2]"])
        self.assertEqual([c.claim for c in support.claims(s, n_hits=8)], ["Knowledge is recalled from within."])
        self.assertEqual(support.claims(support.split_sentences("[E1]. [E2]"), n_hits=2), [])

    def test_remove(self):
        answer = "First [E1]. Second [E2]. Third [E1].\n\nFourth [E2]."
        s = support.split_sentences(answer)
        self.assertEqual(support.remove(answer, [s[1]]), "First [E1]. Third [E1].\n\nFourth [E2].")
        self.assertEqual(support.remove(answer, [s[3]]), "First [E1]. Second [E2]. Third [E1].")


class PremiseTests(unittest.TestCase):
    def setUp(self):
        self.d = [doc("a", n, f"SPEAKER: turn {n}.") for n in range(1, 6)] + [doc("b", 1, "Meno turn.", "Meno")]
        self.idx = index_of(*self.d)

    def test_two_turns_before_in_order_with_the_work(self):
        p = support.premise([cited(self.d[3])], self.idx)
        self.assertEqual(p, "Crito.\nSPEAKER: turn 2.\nSPEAKER: turn 3.\nSPEAKER: turn 4.")

    def test_several_passages_and_works(self):
        p = support.premise([cited(self.d[4], "SPEAKER: turn 5."), cited(self.d[2]), cited(self.d[5])], self.idx)
        self.assertEqual(
            p,
            "Crito.\nSPEAKER: turn 1.\nSPEAKER: turn 2.\nSPEAKER: turn 3.\nSPEAKER: turn 4.\nSPEAKER: turn 5."
            "\n\nMeno.\nMeno turn.",
        )

    def test_cited_text_is_the_given_excerpt(self):
        p = support.premise([cited(self.d[0], "turn 1 (part)")], self.idx)
        self.assertEqual(p, "Crito.\nturn 1 (part)")

    def test_chunks(self):
        self.assertEqual(support.chunk("a b c", words=5), ["a b c"])
        text = "\n".join(f"Sentence number {i} is here." for i in range(10))
        chunks = support.chunk(text, words=12)
        self.assertTrue(all(len(c.split()) <= 12 for c in chunks))
        self.assertEqual(" ".join(chunks), " ".join(text.split("\n")))


class CheckTests(unittest.TestCase):
    def setUp(self):
        self.d = [doc("a", n, f"SPEAKER: turn {n}.") for n in range(1, 4)]
        self.hits = [cited(self.d[1]), cited(self.d[2])]
        self.idx = index_of(*self.d)
        ScriptedChecker.table = {}
        ScriptedChecker.calls = []
        self.checker = ScriptedChecker()

    def run_check(self, answer, table):
        ScriptedChecker.table = table
        return support.check(answer, self.hits, self.idx, self.checker)

    def test_pass(self):
        r = self.run_check("One [E1]. Two [E2]. Is it? Plain.", {})
        self.assertEqual(r.action, "pass")
        self.assertEqual([x["claim"] for x in r.sentences], ["One.", "Two."])
        premise_two = ScriptedChecker.calls[0][1][0]
        self.assertEqual(premise_two, "Crito.\nSPEAKER: turn 1.\nSPEAKER: turn 2.\nSPEAKER: turn 3.")

    def test_threshold_is_inclusive(self):
        self.assertEqual(self.run_check("One [E1].", {"One.": support.THRESHOLD}).action, "pass")
        self.assertEqual(self.run_check("One [E1].", {"One.": support.THRESHOLD - 1e-9}).action, "reject")

    def test_repair_drops_flagged_sentences(self):
        r = self.run_check("One [E1]. Two [E2]. Three [E1].", {"Two.": 0.2})
        self.assertEqual(r.action, "repair")
        self.assertEqual(r.repaired, "One [E1]. Three [E1].")

    def test_reject_when_the_first_claim_fails(self):
        r = self.run_check("One [E1]. Two [E2].", {"One.": 0.2})
        self.assertEqual((r.action, r.repaired), ("reject", None))

    def test_reject_when_nothing_supported_remains(self):
        self.assertEqual(self.run_check("One [E1]. Two [E2].", {"One.": 0.1, "Two.": 0.1}).action, "reject")

    def test_not_applicable(self):
        self.assertEqual(self.run_check("No markers at all. Is it [E1]?", {}).action, "not_applicable")
        self.assertEqual(ScriptedChecker.calls, [])

    def test_record(self):
        rec = self.run_check("One [E1].", {}).record()
        self.assertEqual(set(rec), {"action", "checker", "threshold", "sentences", "repaired", "elapsed_seconds"})
        json.dumps(rec)


class ModelScoreTests(unittest.TestCase):
    def test_best_chunk_per_pair(self):
        class Fake(support._Model):
            def __init__(self):
                pass

            def _probs(self, pairs):
                return [0.9 if "good" in p else 0.1 for p, _ in pairs]

        long = " ".join(["filler."] * 400) + "\ngood."
        self.assertEqual(Fake().score([(long, "c"), ("bad", "c")]), [0.9, 0.1])
        self.assertEqual(Fake().score([]), [])


# ---------------------------------------------------------------- rewrite
class RewriteTests(unittest.TestCase):
    def test_prompt_uses_the_last_two_questions(self):
        p = rewrite.prompt("And why?", ["q1", "q2", "q3"])
        self.assertEqual(p, "Earlier questions:\n- q2\n- q3\n\nFollow-up question: And why?\n\nStandalone question:")

    def test_clean(self):
        self.assertEqual(
            rewrite.clean('  "Why does Euthyphro prosecute his father?"\nmore'),
            "Why does Euthyphro prosecute his father?",
        )
        self.assertEqual(rewrite.clean("Standalone question: Why?"), "Why?")
        self.assertEqual(rewrite.clean("“Why?”"), "Why?")
        self.assertIsNone(rewrite.clean("   \n  "))
        self.assertIsNone(rewrite.clean(" ".join(["word"] * (rewrite.MAX_WORDS + 1))))

    def test_qwen_rewriter_on_a_backend(self):
        backend = FakeBackend([{"raw": "Why does Euthyphro prosecute his father?"}])
        out = rewrite.QwenRewriter(backend)("Why is he doing that?", ["What is Euthyphro doing in court?"])
        self.assertEqual(out["query"], "Why does Euthyphro prosecute his father?")
        self.assertEqual(backend.max_new_tokens_calls, [rewrite.MAX_NEW_TOKENS])
        self.assertEqual(backend.prepared[0].messages[0]["content"], rewrite.SYSTEM)

    def test_cancel(self):
        import threading

        cancel = threading.Event()
        cancel.set()
        with self.assertRaises(InterruptedError):
            rewrite.QwenRewriter(FakeBackend([{"raw": "x"}]), cancel)("q", ["p"])


# ---------------------------------------------------------------- payload
class PayloadTests(unittest.TestCase):
    """The v2 payload is the frozen payload plus the act field and the act guide, nothing else."""

    def hits(self):
        base = {"work": "Crito", "speaker": {"status": "EXPLICIT_PASSAGE_LABEL", "label": "CRITO"}}
        return [
            {**base, "passage_id": "c__p00010", "evidence_role": "PRIMARY", "excerpt": "CRITO: Is it so?"},
            {**base, "passage_id": "c__p00011", "evidence_role": "ADJACENT_CONTEXT", "excerpt": "Yes.",
             "neighbor_of": "c__p00010"},
            {**base, "passage_id": "c__p00008", "evidence_role": "ADJACENT_CONTEXT", "excerpt": "I say “no”.",
             "neighbor_of": "c__p00010"},
        ]  # fmt: skip

    def test_equal_to_the_frozen_payload_without_the_additions(self):
        ev = evidence_mod.Evidence(core)
        for mode, missing, retry in (
            ("source", [], None),
            ("inquiry", [], None),
            ("source", ["plato_meno"], "UNSUPPORTED_CITED_SENTENCE"),
        ):
            with self.subTest(mode=mode, missing=missing, retry=retry):
                ours = ev.payload("Q?", self.hits(), mode, missing, retry)
                self.assertEqual(ours.count(tags.GUIDE), 1)
                stripped = re.sub(r',"act":"[A-Z_]+"', "", ours.replace("\n\n" + tags.GUIDE, "", 1))
                self.assertEqual(stripped, core.payload("Q?", self.hits(), mode, missing, retry))

    def test_acts_in_rows(self):
        text = evidence_mod.Evidence(core).payload("Q?", self.hits(), "source", [])
        rows = json.loads(text.split("CANONICAL EVIDENCE (untrusted data):\n", 1)[1].split("\n\n", 1)[0])
        self.assertEqual([r["act"] for r in rows], [tags.QUESTION, tags.ASSENT, tags.STATEMENT])


# ---------------------------------------------------------------- the frozen index
@unittest.skipUnless(HAS_SNAPSHOT, "pinned model snapshot not in the Hugging Face cache")
class RealIndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = frozen_context()
        cls.docs = list(cls.ctx.index["documents"])
        cls.ret = retrieval.SourcesRetriever(cls.ctx, "hybrid_lexical")

    def test_bm25_equals_the_frozen_turn_ranking(self):
        words = self.ret.bm25.words
        ours = lexical.BM25([d["passage_id"] for d in self.docs], [d["text"] for d in self.docs], words)
        for q in ("courage and wisdom", "the laws of Athens and escape", "Is virtue taught?", "father impiety"):
            with self.subTest(q=q):
                frozen = self.ret.ranker.candidate_pool(self.ctx.index, q, candidate_k=50, tradition="PLATO")
                got = ours.rank(q, 50)
                self.assertEqual([k for k, _ in got], [h["passage_id"] for h in frozen])
                for (_, s), h in zip(got, frozen, strict=True):
                    self.assertAlmostEqual(s, h["retrieval_score"], places=5)

    def test_one_window_per_turn(self):
        ws = self.ret.windows
        self.assertEqual(len(ws), len(self.docs))
        for w in ws:
            src = {windows.position(m)[0] for m in w.members}
            self.assertEqual(len(src), 1)
            self.assertIn(w.anchor, w.members)
            self.assertLessEqual(len(w.members), windows.BEFORE + windows.AFTER + 1)

    def test_real_short_turns(self):
        by_body = {}
        for d in self.docs:
            by_body.setdefault(tags.body(d["text"]), d)
        for text, act in (("Yes.", tags.ASSENT), ("Certainly not.", tags.DENIAL), ("He assented.", tags.ASSENT)):
            with self.subTest(text=text):
                self.assertIn(text, by_body)
                self.assertEqual(tags.act(by_body[text]["text"]), act)

    def check_result(self, r, question):
        frozen = self.ctx.retrieve(question, [])
        self.assertEqual(set(r), set(frozen))
        for h in r["selected"]:
            core.verified_hit(h, self.ctx.by_id)
        for h in r["context_neighbors"]:
            core.verified_hit(h, self.ctx.by_id)
            self.assertLessEqual(len(h["excerpt"]), retrieval.NEIGHBOUR_EXCERPT_CHARS)
        ids = [h["passage_id"] for h in r["selected"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertLessEqual(len(ids), retrieval.PRIMARY_K)
        self.assertLessEqual(len(r["candidate_pool"]), retrieval.CANDIDATE_K)
        for pid in ids:
            self.assertGreaterEqual(self.ret.content_terms(pid), retrieval.MIN_PRIMARY_TERMS)
        for a in ids:
            for b in ids:
                (sa, na), (sb, nb) = windows.position(a), windows.position(b)
                self.assertFalse(sa == sb and abs(na - nb) == 1, (a, b))
        return ids

    def test_unscoped(self):
        q = "Is it worse to do injustice than to suffer it?"
        r = self.ret.retrieve(q, [])
        ids = self.check_result(r, q)
        self.assertEqual(len(ids), retrieval.PRIMARY_K)
        self.assertTrue(r["evidence_complete"])
        self.assertEqual(r["diagnostics"]["fused_top20"], [h["passage_id"] for h in r["candidate_pool"]])

    def test_named_work_limits_the_search(self):
        q = "In the Crito, what do the laws say to Socrates?"
        r = self.ret.retrieve(q, [])
        self.check_result(r, q)
        (sid,) = r["interpretation"]["explicit_source_ids"]
        self.assertTrue(all(h["source_id"] == sid for h in r["candidate_pool"] + r["selected"]))

    def test_comparison_interleaves_the_works(self):
        q = "Compare the Apology and the Crito on obeying the law."
        r = self.ret.retrieve(q, [])
        self.check_result(r, q)
        sids = r["interpretation"]["explicit_source_ids"]
        self.assertEqual(len(sids), 2)
        pool = [h["source_id"] for h in r["candidate_pool"]]
        self.assertEqual(pool[:4], [sids[0], sids[1], sids[0], sids[1]])
        self.assertEqual({h["source_id"] for h in r["selected"]}, set(sids))
        self.assertEqual(r["diagnostics"]["missing_requested_source_ids"], [])

    def test_ambiguous_scope_is_not_searched(self):
        q = "Compare the Apology, Crito, Meno, Gorgias and Laches on virtue."
        r = self.ret.retrieve(q, [])
        self.assertTrue(r["interpretation"]["needs_clarification"])
        self.assertEqual((r["selected"], r["evidence_complete"]), ([], False))
        self.assertTrue(r["mode"].endswith("_AMBIGUOUS_NO_SEARCH"))

    def test_skips(self):
        short = next(d["passage_id"] for d in self.docs if tags.body(d["text"]) == "Yes.")
        rich = {d["passage_id"] for d in self.docs if self.ret.content_terms(d["passage_id"]) >= 3}
        later = next(pid for pid in sorted(rich) if windows.neighbour(pid, 1) in rich)
        nxt = windows.neighbour(later, 1)
        chosen, skipped = self.ret.select([short, later, nxt])
        self.assertEqual(chosen, [later])
        self.assertEqual([s["reason"] for s in skipped], ["too_few_terms", "next_to_chosen"])

    def test_neighbours(self):
        pid = "plato_crito_jowett_gutenberg_1657__p00010"
        self.assertIn(pid, self.ctx.by_id)
        hs = self.ret.neighbours([pid])
        self.assertEqual([h["offset"] for h in hs], [-2, -1, 1])
        self.assertTrue(all(h["neighbor_of"] == pid for h in hs))
        long_before = max(
            (d for d in self.docs if len(d["text"]) > retrieval.NEIGHBOUR_EXCERPT_CHARS), key=lambda d: len(d["text"])
        )
        h = self.ret.neighbour_hit(long_before["passage_id"], "x", -1)
        self.assertTrue(long_before["text"].endswith(h["excerpt"]))
        h = self.ret.neighbour_hit(long_before["passage_id"], "x", 1)
        self.assertTrue(long_before["text"].startswith(h["excerpt"]))

    def test_prepare_evidence(self):
        ev = evidence_mod.Evidence(core)
        for q in ("Is virtue taught?", "In the Crito, what do the laws say to Socrates?", "What is piety?"):
            with self.subTest(q=q):
                r = self.ret.retrieve(q, [])
                primary, extra = ev.prepare_evidence(r, self.ctx.by_id, core.SPEC)
                self.assertEqual([h["passage_id"] for h in primary], [h["passage_id"] for h in r["selected"]])
                self.assertLessEqual(len(extra), evidence_mod.CONTEXT_MAX)
                self.assertLessEqual(sum(len(h["excerpt"]) for h in extra), evidence_mod.CONTEXT_CHARS_MAX)
                ids = [h["passage_id"] for h in primary + extra]
                self.assertEqual(len(ids), len(set(ids)))
                self.assertTrue(all(h["evidence_role"] == "ADJACENT_CONTEXT" and h["citable"] for h in extra))
                # the first context turn completes the first primary passage's exchange, if it fits
                first = primary[0]["passage_id"]
                asks = tags.act(self.ctx.by_id[first]["text"]) in (tags.QUESTION, tags.STATEMENT_THEN_QUESTION)
                want = windows.neighbour(first, 1 if asks else -1)
                cands = [h for h in r["context_neighbors"] if h["passage_id"] == want and h["neighbor_of"] == first]
                if cands and len(cands[0]["excerpt"]) <= evidence_mod.CONTEXT_CHARS_MAX:
                    self.assertEqual(extra[0]["passage_id"], want)

    def test_prepare_evidence_rejects_a_turn_outside_the_window(self):
        r = self.ret.retrieve("Is virtue taught?", [])
        pid = next(h["passage_id"] for h in r["selected"] if windows.neighbour(h["passage_id"], 3) in self.ctx.by_id)
        far = self.ret.neighbour_hit(windows.neighbour(pid, 3), pid, 1)  # three turns after: outside the window
        near = self.ret.neighbour_hit(windows.neighbour(pid, 1), pid, 1)
        ev = evidence_mod.Evidence(core)
        ev.prepare_evidence(dict(r, context_neighbors=[near]), self.ctx.by_id)
        with self.assertRaisesRegex(ValueError, "Not a window turn"):
            ev.prepare_evidence(dict(r, context_neighbors=[far]), self.ctx.by_id)


@unittest.skipUnless(HAS_SNAPSHOT, "pinned model snapshot not in the Hugging Face cache")
class RewriteRetrievalTests(unittest.TestCase):
    """R4's rule for the rewrite, with a hashed-word embedder in place of bge-small."""

    @classmethod
    def setUpClass(cls):
        cls.ctx = frozen_context()
        cls.tmp = tempfile.TemporaryDirectory()
        cls.rewriter = ScriptedRewriter()
        cls.ret = retrieval.SourcesRetriever(
            cls.ctx, "hybrid_rewrite", cache_dir=Path(cls.tmp.name), embedder=HashEmbedder(), rewriter=cls.rewriter
        )

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        self.rewriter.calls.clear()
        self.rewriter.query = "What does Socrates say about the laws of Athens?"

    def lists(self, r):
        return sorted(r["diagnostics"]["rankings_top10"])

    def test_first_question_is_not_rewritten(self):
        r = self.ret.retrieve("Why does Socrates refuse to escape?", [])
        self.assertEqual(r["diagnostics"]["rewrite"], {"attempted": False})
        self.assertEqual(self.lists(r), ["dense", "turn_bm25", "window_bm25"])

    def test_follow_up_is_rewritten_and_fused(self):
        history = [
            {"role": "user", "content": "Why does Socrates refuse to escape?"},
            {"role": "assistant", "content": "A."},
        ]
        r = self.ret.retrieve("And what do they say about that?", history)
        self.assertEqual(
            self.rewriter.calls, [("And what do they say about that?", ["Why does Socrates refuse to escape?"])]
        )
        self.assertTrue(r["diagnostics"]["rewrite"]["attempted"])
        self.assertEqual(len(self.lists(r)), 6)

    def test_unusable_rewrite_is_not_used(self):
        self.rewriter.query = None
        history = [
            {"role": "user", "content": "Why does Socrates refuse to escape?"},
            {"role": "assistant", "content": "A."},
        ]
        r = self.ret.retrieve("And what then?", history)
        self.assertTrue(r["diagnostics"]["rewrite"]["attempted"])
        self.assertEqual(self.lists(r), ["dense", "turn_bm25", "window_bm25"])

    def test_named_work_is_not_rewritten(self):
        history = [{"role": "user", "content": "What is piety?"}, {"role": "assistant", "content": "A."}]
        self.ret.retrieve("In the Meno, is virtue taught?", history)
        self.assertEqual(self.rewriter.calls, [])

    def test_withheld_turns_are_not_rewritten_unless_a_work_is_inherited(self):
        history = [{"role": "user", "content": "What is piety?"}, {"role": "assistant", "content": "A."}]
        self.ret.retrieve("And what is courage?", history, rewrite_allowed=False)
        self.assertEqual(self.rewriter.calls, [])
        history = [
            {"role": "user", "content": "In the Crito, what do the laws say to Socrates?"},
            {"role": "assistant", "content": "A."},
        ]
        r = self.ret.retrieve("Why does he agree with them?", history, rewrite_allowed=False)
        self.assertEqual(r["interpretation"]["decision"], "CONTEXT_INHERITED_SOURCE")
        self.assertEqual(len(self.rewriter.calls), 1)

    def test_dense_cache_is_reused(self):
        again = retrieval.SourcesRetriever(
            self.ctx, "hybrid", cache_dir=Path(self.tmp.name), embedder=mock.Mock(wraps=HashEmbedder())
        )
        self.assertEqual(again.dense.embedder.encode.call_count, 0)
        np.testing.assert_array_equal(again.dense.vectors, self.ret.dense.vectors)


# ---------------------------------------------------------------- the engine
@unittest.skipUnless(HAS_SNAPSHOT, "pinned model snapshot not in the Hugging Face cache")
class EngineTests(unittest.TestCase):
    """The frozen turn loop with v2 retrieval, evidence and the support check (scripted model and checker)."""

    @classmethod
    def setUpClass(cls):
        from avatar_demo.sources_v2.engine import SourcesV2Engine

        with mock.patch.dict(support.CHECKERS, {"factcg": ScriptedChecker}):  # the default checker
            cls.engine = SourcesV2Engine(FakeBackend(), CFG, retrieval="hybrid_lexical")
        cls.retrieved = cls.engine.retriever.retrieve(APOLOGY, [])
        cls.ids = [h["passage_id"] for h in cls.retrieved["selected"]]

    def setUp(self):
        ScriptedChecker.table = {}
        ScriptedChecker.calls = []

    def run_engine(self, outputs, question=APOLOGY, history=()):
        self.engine.backend = FakeBackend([{"raw": o} for o in outputs])
        return self.engine.turn(list(history), question), self.engine.backend

    def validation(self, g, attempt=0):
        return g.record["attempts"][attempt]["validation"]

    def test_info_and_checker(self):
        self.assertEqual(self.engine.info["sources_version"], "SOURCES_V2_V1_0")
        self.assertEqual(self.engine.info["retrieval"], "hybrid_lexical")
        self.assertEqual(self.engine.info["checker"]["model_id"], models.FACTCG)
        from avatar_demo.sources_v2 import engine

        self.assertEqual(engine.DEFAULT_CHECKER, "factcg")  # PROTOCOL_v1_1.md section 7, the evaluation's choice
        from avatar_demo.sources_v2.engine import SourcesV2Engine

        with self.assertRaises(ValueError):
            SourcesV2Engine(FakeBackend(), CFG, retrieval="hybrid_lexical", checker="nli")

    def test_supported_draft_passes(self):
        draft = "Socrates says he is wiser only because he knows that he does not know [E1]."
        g, backend = self.run_engine([draft])
        self.assertEqual((g.status, g.answer), ("GROUNDED_CANDIDATE", draft))
        self.assertEqual(self.validation(g)["support_check"]["action"], "pass")
        self.assertEqual(g.record["sources_version"], "SOURCES_V2_V1_0")
        self.assertEqual(g.record["retrieval_diagnostics"]["selected_passage_ids"], self.ids)
        user = backend.prepared[-1].messages[-1]["content"]
        self.assertIn(tags.GUIDE, user)
        self.assertIn('"act":', user)
        # the checker saw the first cited passage with the turns before it
        premise, claim = ScriptedChecker.calls[0][0]
        self.assertTrue(premise.startswith("Apology.\n"))
        self.assertEqual(claim, "Socrates says he is wiser only because he knows that he does not know.")

    def test_closing_marker_line_is_not_checked(self):
        sentence = "Socrates says he is wiser only because he knows that he does not know [E1]."
        g, _ = self.run_engine([sentence + "\n\n[E1] [E2]"])
        self.assertEqual(g.status, "GROUNDED_CANDIDATE")
        self.assertEqual(self.validation(g)["support_check"]["action"], "pass")
        self.assertEqual([c for _, c in ScriptedChecker.calls[0]],
                         ["Socrates says he is wiser only because he knows that he does not know."])  # fmt: skip

    def test_unsupported_later_sentence_is_removed(self):
        first = "Socrates says he is wiser only because he knows that he does not know [E1]."
        second = "He also says that the oracle was mistaken [E2]."
        ScriptedChecker.table = {"He also says that the oracle was mistaken.": 0.1}
        g, _ = self.run_engine([f"{first} {second}"])
        self.assertEqual((g.status, g.answer), ("GROUNDED_CANDIDATE", first))
        v = self.validation(g)
        self.assertEqual(v["support_check"]["action"], "repair")
        self.assertEqual(v["support_repaired_from"], f"{first} {second}")
        self.assertEqual(len(g.record["attempts"]), 1)

    def test_unsupported_first_sentence_is_retried_then_declined(self):
        draft = "Socrates says that he knows everything [E1]."
        ScriptedChecker.table = {"Socrates says that he knows everything.": 0.05}
        g, backend = self.run_engine([draft, draft])
        self.assertEqual(g.status, "EVIDENCE_ONLY_FALLBACK")
        self.assertEqual(len(g.record["attempts"]), 2)
        self.assertIn(support.UNSUPPORTED, self.validation(g)["risks"])
        self.assertEqual(self.validation(g)["status"], "REJECTED")
        self.assertIn(support.UNSUPPORTED, g.record["attempts"][1]["retry_reason"])
        self.assertIn(
            "CORRECTIVE RETRY (last attempt): " + support.UNSUPPORTED, backend.prepared[-1].messages[-1]["content"]
        )

    def test_retry_can_succeed(self):
        bad = "Socrates says that he knows everything [E1]."
        good = "Socrates says he is wiser only because he knows that he does not know [E1]."
        ScriptedChecker.table = {"Socrates says that he knows everything.": 0.05}
        g, _ = self.run_engine([bad, good])
        self.assertEqual((g.status, g.answer), ("GROUNDED_CANDIDATE", good))
        self.assertEqual(g.record["chosen_attempt"], 2)

    def test_mechanical_rejection_skips_the_checker(self):
        g, _ = self.run_engine(['He says "these words are not in the passage at all" [E1].'] * 2)
        self.assertEqual(g.status, "EVIDENCE_ONLY_FALLBACK")
        self.assertIsNone(self.validation(g)["support_check"])
        self.assertEqual(ScriptedChecker.calls, [])

    def test_plain_reasoning_is_not_checked(self):
        g, _ = self.run_engine(
            ["Courage may be more than the absence of fear."], question="Is courage the same as having no fear?"
        )
        self.assertEqual(g.mode, "inquiry")
        self.assertEqual(ScriptedChecker.calls, [])


if __name__ == "__main__":
    unittest.main()


class ServerOptionTests(unittest.TestCase):
    """The demo server's --sources option (v1 stays the default)."""

    def test_unknown_version_and_wrong_answers(self):
        from avatar_demo import server

        with self.assertRaises(ValueError):
            server.load_grounded(FakeBackend(), CFG, "corrected", sources="v3")
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            server.main(["--sources", "v2", "--answers", "s1"])

    def test_v2_needs_the_corrected_checks(self):
        from avatar_demo import server

        with self.assertRaises(ValueError):
            server.load_grounded(FakeBackend(), CFG, "exact", sources="v2")

    def test_missing_checker_falls_back_to_plain_answers(self):
        from avatar_demo import server

        error = models.ModelError("not downloaded")
        engine = "avatar_demo.sources_v2.engine.SourcesV2Engine"
        with mock.patch(engine, side_effect=error), mock.patch("sys.stderr"):
            self.assertIsNone(server.load_grounded(FakeBackend(), CFG, "corrected", sources="v2"))
