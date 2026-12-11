"""The checker's labelled set: pairs from drafts, the blind sheet, the student subset, the ChatGPT batches."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from i1eval import checker_set as cs


def doc(n, text):
    return {"passage_id": f"s__p{n:05d}", "source_id": "s", "work": "Crito", "text": text, "excerpt": text}


BY_ID = {d["passage_id"]: d for d in (doc(1, "A: one."), doc(2, "B: two."), doc(3, "A: three."))}


def draft(answer, status="GROUNDED_CANDIDATE", system="sources_v1", refs=(1,)):
    hits = [BY_ID["s__p00002"], BY_ID["s__p00003"]]
    return {"system": system, "question": "q", "turn": 0, "normalized_answer": answer, "status": status,
            "candidate_refs": list(refs), "hits": hits}  # fmt: skip


class PairsTests(unittest.TestCase):
    def test_pairs_dedup_and_skip_rejected(self):
        drafts = [
            draft("One claim [E1]. A question [E2]? Two [E2]."),
            draft("One claim [E1].", system="sources_v2"),
            draft("Rejected [E1].", status="REJECTED"),
            draft("No refs.", refs=()),
        ]
        pairs = cs.pairs_from_drafts(drafts, BY_ID)
        self.assertEqual([p["claim"] for p in pairs], ["One claim.", "Two."])
        self.assertEqual([s["system"] for s in pairs[0]["seen"]], ["sources_v1", "sources_v2"])
        self.assertEqual(pairs[0]["premise"], "Crito.\nA: one.\nB: two.")
        self.assertEqual([p["pair_id"] for p in pairs], ["N001", "N002"])


def natural_pairs(n):
    return [{"pair_id": f"N{i:03d}", "premise": f"P{i}", "claim": f"C{i}",
             "seen": [{"system": "sources_v1" if i % 3 else "sources_v2"}]} for i in range(1, n + 1)]  # fmt: skip


class SheetTests(unittest.TestCase):
    def natural(self, n):
        return natural_pairs(n)

    def test_sample_mix_and_key(self):
        natural = self.natural(200)
        inside = cs.sheet_natural(natural, target=120)
        self.assertEqual(len(inside), 120)
        outside = next(p["pair_id"] for p in natural if p["pair_id"] not in inside)
        n = int(outside[1:])
        constructed = [{"item_id": "C01", "from_pair": outside, "type": "negation", "claim": f"not C{n}"}]
        items, key = cs.build_sheet(natural, constructed, target=120)
        self.assertEqual(len(items), 121)
        self.assertEqual(sum(v["origin"] == "constructed" for v in key.values()), 1)
        self.assertEqual(sorted(v["source_id"] for v in key.values() if v["origin"] == "natural"), inside)
        con = next(it for it in items if key[it["item"]]["origin"] == "constructed")
        self.assertEqual((con["premise"], con["claim"]), (f"P{n}", f"not C{n}"))
        systems = [next(p for p in natural if p["pair_id"] == key[it["item"]]["source_id"])["seen"][0]["system"]
                   for it in items if key[it["item"]]["origin"] == "natural"]  # fmt: skip
        self.assertEqual(systems.count("sources_v2"), 60)
        self.assertEqual(set(items[0]), {"item", "premise", "claim"})
        self.assertEqual(cs.build_sheet(natural, constructed, target=120), (items, key))  # seeded
        twin = [{"item_id": "C02", "from_pair": inside[0], "type": "negation", "claim": "x"}]
        with self.assertRaisesRegex(ValueError, "natural items of the sheet"):
            cs.build_sheet(natural, twin, target=120)

    def test_small_set_is_taken_whole_and_bad_constructed_rejected(self):
        items, _ = cs.build_sheet(self.natural(10), [], target=120)
        self.assertEqual(len(items), 10)
        with self.assertRaises(ValueError):
            cs.build_sheet(self.natural(3), [{"item_id": "C1", "from_pair": "N999", "type": "negation", "claim": "x"}])
        with self.assertRaises(ValueError):
            cs.build_sheet(self.natural(3), [{"item_id": "C1", "from_pair": "N001", "type": "other", "claim": "x"}])

    def test_sheet_files(self):
        items, key = cs.build_sheet(self.natural(5), [], target=120)
        items[0]["claim"] = "A </script> tag"
        subset = [items[0]["item"], items[2]["item"]]
        with tempfile.TemporaryDirectory() as tmp:
            paths = cs.write_sheet(items, key, subset, Path(tmp))
            page = paths["student_sheet"].read_text(encoding="utf-8")
            self.assertEqual(page.count("</script>"), 1)
            self.assertNotIn('"origin"', page)
            self.assertNotIn("__", page.replace("__proto__", ""))  # every placeholder filled
            self.assertIn("checker_labels_student_v1_0.json", page)
            self.assertIn(items[2]["claim"], page)
            self.assertNotIn(f'"{items[1]["item"]}"', page)  # only the subset
            self.assertEqual(json.loads(paths["key"].read_text())[items[0]["item"]]["origin"], "natural")
            self.assertEqual(json.loads(paths["subset"].read_text())["items"], subset)
            self.assertEqual(len(cs.read_jsonl(paths["items"])), 5)


class SubsetTests(unittest.TestCase):
    def sheet(self):
        natural = natural_pairs(130)
        outside = [p["pair_id"] for p in natural if p["pair_id"] not in cs.sheet_natural(natural, target=100)]
        types = list(cs.CONSTRUCTED_TYPES) * 6
        constructed = [{"item_id": f"C{i:02d}", "from_pair": outside[i - 1], "type": t, "claim": f"c{i}"}
                       for i, t in enumerate(types, 1)]  # fmt: skip
        items, key = cs.build_sheet(natural, constructed, target=100)
        return items, key, {c["item_id"]: c["type"] for c in constructed}

    def test_composition_order_and_seed(self):
        items, key, types = self.sheet()
        subset = cs.choose_subset(items, key, types)
        self.assertEqual(len(subset), cs.SUBSET_NATURAL + cs.SUBSET_PER_TYPE * len(cs.CONSTRUCTED_TYPES))
        built = [types[key[i]["source_id"]] for i in subset if key[i]["origin"] == "constructed"]
        self.assertEqual(sorted(built), sorted(list(cs.CONSTRUCTED_TYPES) * cs.SUBSET_PER_TYPE))
        order = [it["item"] for it in items]
        self.assertEqual(subset, sorted(subset, key=order.index))  # sheet order
        self.assertEqual(cs.choose_subset(items, key, types), subset)  # seeded

    def test_small_sheet_takes_what_exists(self):
        items, key = cs.build_sheet(natural_pairs(10), [], target=120)
        self.assertEqual(len(cs.choose_subset(items, key, {})), 10)


RULES = (
    "# Rules\n\nIntro.\n\n## 1. The item\n\nPremise and claim.\n\n## 3. Rules\n\n9. When in doubt.\n\n"
    "## 4. Procedure\n\nDo not open the key.\n"
)


class ChatGPTTests(unittest.TestCase):
    def items(self, n):
        return [{"item": f"L{i:03d}", "premise": f"Crito.\nA: p{i}.", "claim": f"c{i}."} for i in range(1, n + 1)]

    def test_rules_sections_one_to_three_only(self):
        r = cs.rules_for_chatgpt(RULES)
        self.assertTrue(r.startswith("## 1. The item"))
        self.assertIn("9. When in doubt.", r)
        self.assertNotIn("Procedure", r)
        self.assertNotIn("key", r)

    def test_real_rules_file(self):
        r = cs.rules_for_chatgpt(cs.RULES_FILE.read_text(encoding="utf-8"))
        self.assertIn("9. **When in doubt, do not give SUPPORTED.**", r)
        self.assertNotIn("pairs_key", r)

    def test_batches_cover_items_once_in_order(self):
        items = self.items(50)
        batches = cs.chatgpt_batches(items, RULES, size=24)
        self.assertEqual([len(b["items"]) for b in batches], [24, 24, 2])
        self.assertEqual([i for b in batches for i in b["items"]], [it["item"] for it in items])
        m = batches[2]["message"]
        self.assertIn("This is batch 3 of 3. It has 2 items, L049 to L050.", m)
        self.assertIn('<item id="L049">\n<premise>\nCrito.\nA: p49.\n</premise>\n<claim>c49.</claim>\n</item>', m)
        self.assertNotIn("L001", m)
        self.assertIn('{"item": "L049", "reason": "...", "label": "SUPPORTED"}', m)  # the example uses this batch
        self.assertNotIn("__", m)
        self.assertEqual(batches[0]["name"], "batch_01_of_03")

    def test_no_key_information_in_messages(self):
        natural = natural_pairs(30)
        source = next(p["pair_id"] for p in natural if p["pair_id"] not in cs.sheet_natural(natural, target=20))
        constructed = [{"item_id": "C01", "from_pair": source, "type": "negation", "claim": "changed claim"}]
        items, _ = cs.build_sheet(natural, constructed, target=20)
        self.assertIn("changed claim", "".join(it["claim"] for it in items))
        text = "".join(b["message"] for b in cs.chatgpt_batches(items, RULES))
        for word in ("natural", "constructed", "negation", source, "C01", "sources_v"):
            self.assertNotIn(word, text)

    def test_write_chatgpt(self):
        batches = cs.chatgpt_batches(self.items(3), RULES)
        with tempfile.TemporaryDirectory() as tmp:
            paths = cs.write_chatgpt(batches, Path(tmp))
            self.assertEqual([p.name for p in paths], ["batch_01_of_01.md"])
            self.assertEqual(json.loads((Path(tmp) / "batches_v1_0.json").read_text()),
                             {"batch_01_of_01": ["L001", "L002", "L003"]})  # fmt: skip


class ReplyTests(unittest.TestCase):
    EXPECTED = ("L001", "L002")

    def test_valid_reply_in_a_code_block(self):
        text = (
            "```jsonl\n"
            '{"item": "L001", "reason": "Stated in the premise.", "label": "SUPPORTED"}\n'
            '{"item": "L002", "reason": "Wrong speaker {B}.", "label": "NOT_SUPPORTED"},\n'
            "```"
        )
        labels, problems = cs.parse_reply(text, self.EXPECTED)
        self.assertEqual(problems, [])
        self.assertEqual(labels["L002"], {"label": "NOT_SUPPORTED", "note": "Wrong speaker {B}."})

    def test_problems_are_reported_not_repaired(self):
        text = (
            '{"item": "L001", "reason": "r", "label": "NOT SUPPORTED"}\n'
            '{"item": "L009", "reason": "r", "label": "SUPPORTED"}\n'
            '{"item": "L002", "reason": "r", "label": "SUPPORTED"}\n'
            '{"item": "L002", "reason": "r", "label": "SUPPORTED"}\n'
            "{not json}\n"
        )
        labels, problems = cs.parse_reply(text, self.EXPECTED)
        self.assertEqual(set(labels), {"L002"})
        joined = " | ".join(problems)
        for part in ("unknown label for L001", "not in this batch: 'L009'", "given twice: L002", "not JSON",
                     "1 items without a valid label"):  # fmt: skip
            self.assertIn(part, joined)

    def test_empty_reply(self):
        labels, problems = cs.parse_reply("Sorry, I cannot help.", self.EXPECTED)
        self.assertEqual(labels, {})
        self.assertEqual(problems, ["2 items without a valid label, first ['L001', 'L002']"])


if __name__ == "__main__":
    unittest.main()
