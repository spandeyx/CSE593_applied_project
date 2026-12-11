"""Conversation mode v2 (socratic_v2/): features, record checks, parsing, tensions, moves, controller."""

from __future__ import annotations

import json
import unittest

from fakes import FakeBackend

from avatar_demo.conversation import Conversation
from avatar_demo.socratic_v2 import moves
from avatar_demo.socratic_v2.commitments import MAX_NEW, Commitment, Record, verbatim
from avatar_demo.socratic_v2.controller import SocraticController
from avatar_demo.socratic_v2.extract import SYSTEM, Extraction, Extractor, ParseError, exchange_text, parse
from avatar_demo.socratic_v2.features import features
from avatar_demo.socratic_v2.tensions import MAX_EARLIER, THRESHOLD, assess

PARTNER = "So would you say that a reckless man, who has no fear at all, is courageous?"


def item(kind="definition", quote="", proposition="P.", asked=""):
    return {"kind": kind, "quote": quote, "proposition": proposition, "asked": asked}


def extraction(*new, withdrawn=(), conflicts=()):
    return {"new": list(new), "withdrawn": list(withdrawn), "conflicts": list(conflicts)}


class FakeNLI:
    model_id = "fake-nli"

    def __init__(self, scores=None, default=0.0):
        self.scores = scores or {}  # (premise, hypothesis) -> probability
        self.default = default
        self.calls = []

    def contradiction(self, pairs):
        self.calls.append(list(pairs))
        return [self.scores.get(p, self.default) for p in pairs]


class FeatureTests(unittest.TestCase):
    def test_hedges(self):
        for text in ("I suppose so.", "Yes, if you like.", "Maybe it is.", "I'm not sure, perhaps."):
            self.assertTrue(features(text).hedged, text)
        for text in ("I think courage is knowledge.", "Yes."):
            self.assertFalse(features(text).hedged, text)

    def test_assent_and_dissent_open_the_turn(self):
        self.assertTrue(features("Yes, that seems right.").assents)
        self.assertTrue(features("No, I don't think so.").dissents)
        self.assertFalse(features("I said no such thing about it.").dissents)

    def test_states_view(self):
        self.assertTrue(features("Courage is standing firm when you are afraid.").states_view)
        self.assertTrue(features("Courage is acting well despite fear. Do you agree?").states_view)
        self.assertFalse(features("Is courage the same as having no fear?").states_view)
        self.assertFalse(features("Yes, I agree with that completely.").states_view)

    def test_requests(self):
        self.assertTrue(features("What do you think courage is?").asks_view)
        self.assertTrue(features("Can you summarise where we are?").asks_summary)
        self.assertTrue(features("I give up, I have no idea.").ending)
        self.assertTrue(features("On reflection, I was wrong about that.").revising)
        self.assertTrue(features("Brave acts, for example running into a fire.").gives_examples)
        self.assertTrue(features("It is good because it helps people.").gives_reason)


class RecordTests(unittest.TestCase):
    def setUp(self):
        self.r = Record()

    def test_verbatim(self):
        self.assertTrue(verbatim("courage is having no fear", "I think courage is having no fear."))
        self.assertTrue(verbatim("Courage is having no fear.", "I think courage is having no fear, really"))
        self.assertTrue(verbatim("it\u2019s brave", "I'd say it's brave"))
        self.assertFalse(verbatim("courage means no fear", "I think courage is having no fear."))
        self.assertFalse(verbatim("  ", "anything"))

    def test_keeps_a_verbatim_definition(self):
        user = "I think courage is having no fear."
        out = self.r.apply(extraction(item(quote="courage is having no fear")), 1, user, "")
        self.assertEqual([c.id for c in out.added], ["c1"])
        self.assertEqual(self.r.items[0].kind, "definition")
        self.assertEqual(out.dropped, [])

    def test_drops_words_the_user_did_not_say(self):
        out = self.r.apply(extraction(item(quote="courage means no fear")), 1, "Courage is having no fear.", "")
        self.assertEqual(out.added, [])
        self.assertEqual(out.dropped[0]["reason"], "quote_not_in_user_turn")

    def test_drops_the_partners_words_given_as_the_users(self):
        out = self.r.apply(extraction(item("thesis", quote="a reckless man")), 2, "Hmm, let me think.", PARTNER)
        self.assertEqual(out.dropped[0]["reason"], "quote_not_in_user_turn")

    def test_admission_needs_the_partners_words_and_agreement(self):
        asked = "a reckless man, who has no fear at all, is courageous"
        ok = self.r.apply(
            extraction(item("admission", "Yes", "A reckless man is courageous.", asked)), 2, "Yes.", PARTNER
        )
        self.assertEqual(len(ok.added), 1)
        self.assertEqual(self.r.items[0].asked, asked)
        r = Record()
        bad = r.apply(extraction(item("admission", "Yes", "X.", "a reckless woman")), 2, "Yes.", PARTNER)
        self.assertEqual(bad.dropped[0]["reason"], "asked_not_in_partner_turn")
        no = r.apply(extraction(item("admission", "No", "X.", asked)), 2, "No, not at all.", PARTNER)
        self.assertEqual(no.dropped[0]["reason"], "no_clear_agreement")
        silent = r.apply(extraction(item("admission", "Hmm", "X.", asked)), 2, "Hmm.", PARTNER)
        self.assertEqual(silent.dropped[0]["reason"], "no_clear_agreement")

    def test_hedged_sentence_makes_the_item_hypothetical(self):
        user = "Fine. I suppose courage is a kind of endurance."
        self.r.apply(extraction(item(quote="courage is a kind of endurance")), 3, user, "")
        self.assertEqual(self.r.items[0].kind, "hypothetical")
        r = Record()
        asked = "a reckless man, who has no fear at all, is courageous"
        r.apply(extraction(item("admission", "Yes", "X.", asked)), 2, "Yes, if you like.", PARTNER)
        self.assertEqual(r.items[0].kind, "hypothetical")

    def test_hedged_agreement_is_kept_as_hypothetical(self):
        asked = "a reckless man, who has no fear at all, is courageous"
        out = self.r.apply(
            extraction(item("admission", "I guess so", "X.", asked)), 2, "I guess so, if you put it that way.", PARTNER
        )
        self.assertEqual(len(out.added), 1)
        self.assertEqual(self.r.items[0].kind, "hypothetical")

    def test_unknown_kind_and_bad_proposition(self):
        out = self.r.apply(
            extraction(item("hypothetical", quote="no fear"), item(quote="no fear", proposition=" ")), 1, "no fear", ""
        )
        self.assertEqual([d["reason"] for d in out.dropped], ["unknown_kind", "bad_proposition"])

    def test_duplicates_and_limit(self):
        user = "Courage is knowledge. Wisdom is knowledge. Justice is order. Piety is care."
        quotes = [
            "Courage is knowledge",
            "Wisdom is knowledge",
            "Justice is order",
            "Piety is care",
            "Courage is knowledge",
        ]
        out = self.r.apply(extraction(*[item(quote=q) for q in quotes]), 1, user, "")
        self.assertEqual(len(out.added), MAX_NEW)
        self.assertEqual([d["reason"] for d in out.dropped], ["too_many_items", "already_recorded"])

    def test_same_yes_to_different_questions_is_kept(self):
        self.r.apply(extraction(item("admission", "Yes", "A.", "Is A true?")), 1, "Yes.", "Is A true?")
        out = self.r.apply(extraction(item("admission", "Yes", "B.", "Is B true?")), 2, "Yes.", "Is B true?")
        self.assertEqual(len(out.added), 1)

    def test_withdrawal(self):
        self.r.apply(extraction(item(quote="courage is having no fear")), 1, "courage is having no fear", "")
        out = self.r.apply(
            extraction(withdrawn=[{"id": "c1", "quote": "I take that back"}]), 2, "I take that back.", ""
        )
        self.assertEqual(out.withdrawn, ["c1"])
        self.assertEqual(self.r.items[0].status, "withdrawn")
        out = self.r.apply(
            extraction(withdrawn=[{"id": "c1", "quote": "I take that back"}]), 3, "I take that back.", ""
        )
        self.assertEqual(out.dropped[0]["reason"], "no_such_active_item")
        r = Record()
        r.apply(extraction(item(quote="no fear")), 1, "no fear", "")
        out = r.apply(extraction(withdrawn=[{"id": "c1", "quote": "forget it"}]), 2, "Hmm, fear again.", "")
        self.assertEqual(out.dropped[0]["reason"], "no_withdrawal_in_user_turn")

    def test_withdrawal_by_a_revision_phrase(self):
        # The model quotes the withdrawn item, not the withdrawing words (development smoke).
        self.r.apply(extraction(item(quote="no fear")), 1, "Courage is no fear.", "")
        user = "Actually, I take back my first definition; courage needs fear."
        out = self.r.apply(extraction(withdrawn=[{"id": "c1", "quote": "Courage is no fear."}]), 2, user, "")
        self.assertEqual(out.withdrawn, ["c1"])
        self.assertEqual(self.r.items[0].withdrawn_quote.lower(), "i take back")

    def test_conflicts_map_to_new_ids(self):
        self.r.apply(extraction(item(quote="courage is having no fear")), 1, "courage is having no fear", "")
        user = "Then courage needs some fear."
        out = self.r.apply(
            extraction(item("thesis", quote="courage needs some fear"), conflicts=[{"new": 0, "with": "c1"}]),
            2,
            user,
            "",
        )
        self.assertEqual(out.conflicts, [("c2", "c1")])
        out = self.r.apply(extraction(conflicts=[{"new": 5, "with": "c1"}]), 3, "x", "")
        self.assertEqual(out.conflicts, [])


class ParseTests(unittest.TestCase):
    def test_plain_and_fenced(self):
        obj = {"new": [item(quote="q")], "withdrawn": [], "conflicts": [{"new": 0, "with": "c1"}]}
        self.assertEqual(parse(json.dumps(obj))["conflicts"], [{"new": 0, "with": "c1"}])
        self.assertEqual(len(parse("```json\n" + json.dumps(obj) + "\n```")["new"]), 1)
        self.assertEqual(parse('Here: {"new": []} and {"x": 1}'), {"new": [], "withdrawn": [], "conflicts": []})

    def test_missing_fields_default_to_empty(self):
        out = parse('{"new": [{"kind": "thesis", "quote": "q", "proposition": "p"}]}')
        self.assertEqual(out["new"][0]["asked"], "")

    def test_errors(self):
        for raw in (
            "no json",
            '{"new": "x"}',
            '{"new": [{"quote": 3}]}',
            '{"conflicts": [{"new": "0", "with": "c1"}]}',
        ):
            with self.assertRaises(ParseError, msg=raw):
                parse(raw)

    def test_exchange_text_lists_the_record(self):
        c = Commitment("c1", 1, "admission", "Yes", "P.", asked="Is it so?")
        text = exchange_text([c], "Is it so?", "Yes.", 2)
        self.assertIn('c1 (admission, turn 1): "Yes" (agreeing to: "Is it so?")', text)
        self.assertIn("User's reply (turn 2):", text)
        self.assertIn("(nothing yet)", exchange_text([], "", "Hi", 1))


class TensionTests(unittest.TestCase):
    def items(self):
        a = Commitment("c1", 1, "definition", "q1", "Courage is having no fear.")
        b = Commitment("c2", 2, "admission", "Yes", "A reckless man has no fear but is not courageous.", asked="x")
        h = Commitment("c3", 2, "hypothetical", "q3", "Courage is endurance.")
        return a, b, h

    def test_the_nli_decides_and_the_models_list_is_recorded(self):
        a, b, h = self.items()
        nli = FakeNLI({(a.proposition, b.proposition): THRESHOLD})
        found = assess(nli, [a, b, h], [b, h], set())
        self.assertEqual([(t.new, t.earlier, t.confirmed, t.model_listed) for t in found], [("c2", "c1", True, False)])
        self.assertTrue(assess(nli, [a, b], [b], {("c2", "c1")})[0].model_listed)
        low = FakeNLI(default=THRESHOLD - 0.01)
        self.assertFalse(assess(low, [a, b], [b], {("c2", "c1")})[0].confirmed)  # the model's list alone
        self.assertFalse(assess(None, [a, b], [b], {("c2", "c1")})[0].confirmed)
        self.assertIsNone(assess(None, [a, b], [b], set())[0].nli)

    def test_withdrawn_and_hedged_items_take_no_part(self):
        a, b, h = self.items()
        a.status = "withdrawn"
        self.assertEqual(assess(FakeNLI(default=1.0), [a, b, h], [b], set()), [])

    def test_most_recent_earlier_items_only(self):
        earlier = [Commitment(f"c{i}", i, "thesis", f"q{i}", f"P{i}.") for i in range(1, MAX_EARLIER + 3)]
        new = Commitment("cn", 99, "thesis", "qn", "Pn.")
        found = assess(FakeNLI(), [*earlier, new], [new], set())
        self.assertEqual([t.earlier for t in found], [c.id for c in earlier[-MAX_EARLIER:]])

    def test_both_directions(self):
        a, b, _ = self.items()
        nli = FakeNLI({(b.proposition, a.proposition): 0.8})
        self.assertEqual(assess(nli, [a, b], [b], {("c2", "c1")})[0].nli, 0.8)


def C(cid, turn, kind="definition", quote="q", status="active", asked=""):
    return Commitment(cid, turn, kind, quote, "P.", asked=asked, status=status)


class SelectTests(unittest.TestCase):
    def sel(self, text, turn=1, items=(), tensions=(), previous=(), view_stated=False):
        return moves.select(features(text), turn, list(items), list(tensions), list(previous), view_stated)

    def test_rule_order(self):
        self.assertEqual(self.sel("I give up, what is the summary?")[0], moves.CLOSE_IN_APORIA)
        self.assertEqual(self.sel("Can you sum up where we are?")[0], moves.SUMMARISE_AND_CHECK)
        self.assertEqual(self.sel("What do you think courage is?")[0], moves.ANSWER_REQUEST)
        self.assertEqual(self.sel("Yes, I suppose.", tensions=[("c2", "c1")])[:2], (moves.RAISE_TENSION, 4))
        self.assertEqual(self.sel("Yes, I suppose.")[0], moves.CHECK_SINCERITY)
        self.assertEqual(self.sel("Brave people, for example firefighters.")[0], moves.REJECT_EXAMPLE)
        self.assertEqual(self.sel("Courage is facing danger without any fear.")[0], moves.PROBE_REASON)
        self.assertEqual(self.sel("No.")[0], moves.SECURE_PREMISE)
        self.assertEqual(self.sel("Yes.")[0], moves.DRAW_IMPLICATION)
        self.assertEqual(self.sel("Is courage good?")[0], moves.ASK_DEFINITION)
        self.assertEqual(self.sel("Is courage good?", items=[C("c1", 1)])[0], moves.TEST_COUNTEREXAMPLE)

    def test_no_definition_request_once_a_view_was_stated(self):
        # With the record off nothing is ever on record; an earlier stated view must still count.
        self.assertEqual(self.sel("Is courage good?", turn=4, view_stated=True)[0], moves.TEST_COUNTEREXAMPLE)

    def test_periodic_summary(self):
        items = [C(f"c{i}", i) for i in range(1, 4)]
        self.assertEqual(self.sel("Hmm.", turn=6, items=items)[:2], (moves.SUMMARISE_AND_CHECK, 6))
        self.assertNotEqual(self.sel("Hmm.", turn=6, items=items[:2])[0], moves.SUMMARISE_AND_CHECK)

    def test_no_repeat_gives_way_to_rotation(self):
        move, rule, _ = self.sel("No.", previous=[moves.SECURE_PREMISE])
        self.assertEqual((move, rule), (moves.TEST_COUNTEREXAMPLE, 12))
        move, rule, _ = self.sel("Yes.", previous=[moves.DRAW_IMPLICATION])
        self.assertEqual((move, rule), (moves.TEST_COUNTEREXAMPLE, 12))

    def test_rotation_alternates(self):
        items = [C("c1", 1)]
        self.assertEqual(self.sel("Hmm.", items=items, previous=[moves.TEST_COUNTEREXAMPLE])[0], moves.DRAW_IMPLICATION)
        prev = [moves.TEST_COUNTEREXAMPLE, moves.DRAW_IMPLICATION]
        self.assertEqual(self.sel("Hmm.", items=items, previous=prev)[0], moves.TEST_COUNTEREXAMPLE)
        prev = [moves.TEST_COUNTEREXAMPLE, moves.DRAW_IMPLICATION, moves.DRAW_IMPLICATION]
        self.assertEqual(
            self.sel("Hmm.", items=items, previous=[*prev, moves.TEST_COUNTEREXAMPLE])[0], moves.DRAW_IMPLICATION
        )

    def test_requests_may_repeat(self):
        self.assertEqual(self.sel("What do you think?", previous=[moves.ANSWER_REQUEST])[0], moves.ANSWER_REQUEST)


class ComposeTests(unittest.TestCase):
    def test_block(self):
        items = [C("c1", 1, quote="courage is having no fear"), C("c2", 2, "admission", "Yes", asked="Is X so?"),
                 C("c3", 3, "hypothetical", "maybe endurance"), C("c4", 3, status="withdrawn")]  # fmt: skip
        plan = moves.compose(moves.Plan(moves.PROBE_REASON, 8), items, "(Spoken reply: one question.)")
        lines = plan.block.splitlines()
        self.assertEqual(lines[0], moves.NOTES_HEADER)
        self.assertEqual(lines[1], "Move: " + moves.INSTRUCTIONS[moves.PROBE_REASON])
        self.assertIn('- turn 1: "courage is having no fear"', lines)
        self.assertIn('- turn 2: to your words "Is X so?" the user answered "Yes"', lines)
        self.assertIn('- turn 3: "maybe endurance" (said tentatively)', lines)
        hedged = moves.describe(C("c5", 4, "hypothetical", "I guess so", asked="Is Y so?"))
        self.assertEqual(hedged, 'turn 4: to your words "Is Y so?" the user answered "I guess so" (said tentatively)')
        self.assertNotIn("c4", plan.memory)
        self.assertEqual(lines[-1], "(Spoken reply: one question.)")

    def test_tension_quotes_both(self):
        items = [C("c1", 1, quote="no fear"), C("c2", 2, quote="needs fear")]
        plan = moves.compose(moves.Plan(moves.RAISE_TENSION, 4, ("c2", "c1")), items, None)
        self.assertIn('(turn 1: "no fear") and (turn 2: "needs fear")', plan.block)

    def test_memory_is_limited_to_the_latest(self):
        items = [C(f"c{i}", i, quote=f"q{i}") for i in range(1, 9)]
        plan = moves.compose(moves.Plan(moves.DRAW_IMPLICATION, 12), items, None)
        self.assertEqual(plan.memory, [f"c{i}" for i in range(9 - moves.MEMORY_ITEMS, 9)])

    def test_fixed_lines(self):
        for move in moves.MOVES:
            block = moves.compose(moves.Plan(move, 1), [], None).block
            self.assertEqual(moves.ANSWER_FIRST in block, move not in moves.NO_ANSWER_FIRST, move)
            self.assertEqual(moves.ONE_QUESTION in block, move != moves.CLOSE_IN_APORIA, move)

    def test_feature_based_instructions_are_conditional(self):
        for move in (moves.REJECT_EXAMPLE, moves.PROBE_REASON, moves.SECURE_PREMISE, moves.CHECK_SINCERITY):
            self.assertRegex(moves.INSTRUCTIONS[move], r"^(?:If|The user may)", move)

    def test_every_move_has_an_instruction(self):
        self.assertEqual(set(moves.INSTRUCTIONS), set(moves.MOVES))


class ScriptedExtractor:
    """Returns scripted extraction objects (or exceptions) in order."""

    max_new_tokens = 1

    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    def __call__(self, active, partner, user, turn):
        self.calls.append({"active": [c.id for c in active], "partner": partner, "user": user, "turn": turn})
        out = self.outputs.pop(0) if self.outputs else extraction()
        if isinstance(out, Exception):
            return Extraction(turn=turn, error=str(out))
        return Extraction(turn=turn, raw=json.dumps(out), parsed=out)


class ControllerTests(unittest.TestCase):
    def run_turns(self, ctl, turns):
        history = []
        plans = []
        for i, (user, answer) in enumerate(turns, 1):
            plans.append(ctl.plan(user, i, None))
            before = list(history)
            history += [{"role": "user", "content": user}, {"role": "assistant", "content": answer}]
            ctl.after_answer(before, user)
        ctl.wait()
        return plans

    def test_tension_is_raised_once_and_then_recorded(self):
        second = item("thesis", quote="courage needs some fear", proposition="Q.")
        ex = ScriptedExtractor(
            [
                extraction(item(quote="courage is having no fear")),
                extraction(second, conflicts=[{"new": 0, "with": "c1"}]),
            ]
        )
        ctl = SocraticController(ex, FakeNLI(default=0.9), background=True)
        turns = [("I think courage is having no fear.", "Why?"), ("Well, courage needs some fear.", "Hm."),
                 ("Hmm.", "..."), ("Hmm.", "...")]  # fmt: skip
        plans = self.run_turns(ctl, turns)
        self.assertEqual(plans[2].move, moves.RAISE_TENSION)
        self.assertEqual(plans[2].tension, ("c2", "c1"))
        self.assertNotEqual(plans[3].move, moves.RAISE_TENSION)
        self.assertEqual(ex.calls[1]["partner"], "Why?")
        self.assertEqual(ex.calls[1]["active"], ["c1"])
        rec = ctl.record()
        self.assertEqual(rec["tensions"][0]["raised_turn"], 3)
        self.assertEqual(len(rec["extractions"]), 4)

    def test_failed_extraction_changes_nothing(self):
        ctl = SocraticController(ScriptedExtractor([RuntimeError("boom")]), None, background=False)
        self.run_turns(ctl, [("Courage is knowledge of what to fear.", "Why?")])
        rec = ctl.record()
        self.assertEqual(rec["items"], [])
        self.assertEqual(rec["extractions"][0]["extraction"]["error"], "boom")

    def test_withdrawn_item_closes_its_tension(self):
        ex = ScriptedExtractor([
            extraction(item(quote="no fear")),
            extraction(item("thesis", quote="needs fear"), conflicts=[{"new": 0, "with": "c1"}],
                       withdrawn=[{"id": "c1", "quote": "I take back no fear"}]),
        ])  # fmt: skip
        ctl = SocraticController(ex, FakeNLI(default=0.9), background=False)
        plans = self.run_turns(ctl, [("no fear", "a"), ("I take back no fear; it needs fear", "b"), ("Hmm.", "c")])
        self.assertNotEqual(plans[2].move, moves.RAISE_TENSION)

    def test_selector_only(self):
        ctl = SocraticController(None, None, background=False)
        plans = self.run_turns(ctl, [("I think courage is having no fear.", "Why?"), ("Yes.", "Then?")])
        self.assertEqual([p.move for p in plans], [moves.PROBE_REASON, moves.DRAW_IMPLICATION])
        self.assertEqual(ctl.record(), {"items": [], "tensions": [], "extractions": []})
        self.assertFalse(ctl.info["record"])

    def test_selector_only_asks_for_a_definition_only_before_any_view(self):
        ctl = SocraticController(None, None, background=False)
        plans = self.run_turns(ctl, [("Is courage good?", "a"), ("Courage is facing danger without any fear.", "b"),
                                     ("Hmm.", "c"), ("Is that right?", "d")])  # fmt: skip
        self.assertEqual(plans[0].move, moves.ASK_DEFINITION)
        self.assertNotIn(moves.ASK_DEFINITION, [p.move for p in plans[1:]])

    def test_reset(self):
        ctl = SocraticController(ScriptedExtractor([extraction(item(quote="no fear"))]), None, background=False)
        self.run_turns(ctl, [("no fear", "a")])
        ctl.reset()
        self.assertEqual(ctl.record(), {"items": [], "tensions": [], "extractions": []})
        self.assertEqual(ctl.moves, [])
        self.assertFalse(ctl.view_stated)


class ExtractorTests(unittest.TestCase):
    def test_runs_on_the_backend(self):
        raw = json.dumps(extraction(item(quote="no fear")))
        backend = FakeBackend(outputs=[{"raw": raw, "generated_tokens": 20}])
        out = Extractor(backend)([], "", "no fear", 1)
        self.assertEqual(out.parsed["new"][0]["quote"], "no fear")
        self.assertEqual(backend.max_new_tokens_calls, [Extractor(backend).max_new_tokens])
        self.assertEqual(backend.prepared[0].messages[0], {"role": "system", "content": SYSTEM})
        self.assertEqual(len(backend.prepared[0].messages), 2)  # no history: one exchange only

    def test_errors_are_recorded(self):
        out = Extractor(FakeBackend(outputs=[{"raw": "not json"}]))([], "", "x", 1)
        self.assertTrue(out.error.startswith("parse:"))
        out = Extractor(FakeBackend(outputs=[RuntimeError("gpu")]))([], "", "x", 1)
        self.assertIn("gpu", out.error)


class ConversationTests(unittest.TestCase):
    def conv(self, outputs, controller, voice=True):
        backend = FakeBackend(outputs=outputs)
        conv = Conversation(
            backend, "SYSTEM", voice_style="VOICE", voice_reminder="(REMINDER)", voice_mode=voice, controller=controller
        )
        return conv, backend

    def test_block_in_prompt_only_and_record_after_answer(self):
        ex = ScriptedExtractor([extraction(item(quote="courage is having no fear"))])
        ctl = SocraticController(ex, None, background=False)
        conv, backend = self.conv([{"raw": "Why do you say so?"}, {"raw": "And then?"}], ctl)
        r1 = conv.turn("I think courage is having no fear.")
        self.assertEqual(r1.controller["plan"]["move"], moves.PROBE_REASON)
        block = r1.controller["plan"]["block"]
        self.assertTrue(block.endswith("(REMINDER)"))
        self.assertEqual(backend.prepared[0].messages[-1]["content"], f"I think courage is having no fear.\n\n{block}")
        self.assertEqual(conv.history[0]["content"], "I think courage is having no fear.")
        r2 = conv.turn("Because fear stops action.")
        self.assertEqual([c["id"] for c in r2.controller["items"]], ["c1"])
        self.assertEqual(ex.calls[0]["partner"], "")
        self.assertEqual(ex.calls[0]["turn"], 1)

    def test_prompt_contains_the_block(self):
        ctl = SocraticController(ScriptedExtractor([]), None, background=False)
        conv, backend = self.conv([{"raw": "What do you mean by it?"}], ctl)
        r = conv.turn("Is courage good?")
        self.assertIn(r.controller["plan"]["block"], backend.prepared[0].prompt)

    def test_without_controller_the_prompt_is_unchanged(self):
        conv, backend = self.conv([{"raw": "A."}], None)
        r = conv.turn("Is courage good?")
        self.assertEqual(r.controller, {})
        self.assertIn("Is courage good?\n\n(REMINDER)", backend.prepared[0].prompt)

    def test_no_record_after_a_failed_answer(self):
        ex = ScriptedExtractor([])
        conv, _ = self.conv([RuntimeError("gpu")], SocraticController(ex, None, background=False))
        r = conv.turn("Courage is knowledge of what to fear.")
        self.assertEqual(r.status, "MODEL_ERROR")
        self.assertIn("plan", r.controller)
        self.assertEqual(ex.calls, [])

    def test_reset_clears_the_record(self):
        ctl = SocraticController(ScriptedExtractor([extraction(item(quote="no fear"))]), None, background=False)
        conv, _ = self.conv([{"raw": "Why?"}], ctl)
        conv.turn("no fear")
        conv.reset()
        self.assertEqual(ctl.record()["items"], [])


if __name__ == "__main__":
    unittest.main()
