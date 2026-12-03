"""S1 v0.1 offline source integrity and baseline invariance tests. No GPUs."""
from __future__ import annotations
import hashlib
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src/inference"))
sys.path.insert(0,str(ROOT/"src/retrieval"))
import s1_cli_v0_1 as s1
import s1_canonical_bm25_v0_1 as bm25


def hashtext(t):return hashlib.sha256(t.encode()).hexdigest()


def sample(sid, pids):
    return {"batch_id":sid+"__batch_001", "source_id":sid,
            "work":"Synthetic work: DO NOT CITE AS PLATO" if sid.startswith("plato_") else "Synthetic Xenophon",
            "passages":[{"passage_id":f"{sid}__p{i:05d}", "text":txt,"text_sha256":hashtext(txt)} for i,txt in enumerate(pids,1)]}

class S1Tests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.source=self.root/bm25.BATCHES_REL
        self.source.parent.mkdir(parents=True,exist_ok=True)
        lines=[
            sample("plato_synthetic_a",["SOCRATES: Courage is questioned in the face of fear and danger.", "LACHES: Fear does not by itself settle courage.", "SOCRATES: Justice and law are distinct questions that call for inquiry."]),
            sample("plato_synthetic_b",["SOCRATES: Examine whether obedience to an unjust law is right.", "SOCRATES: A definition of justice requires examination."]),
            sample("xenophon_synthetic_x",["XENOPHON: Justice concerns the law in this invented example."])
        ]
        self.source.write_text("\n".join(json.dumps(x) for x in lines)+"\n",encoding="utf-8")
        self.indexpath=self.root/bm25.INDEX_REL
        self.idx=bm25.build_index(self.source,self.indexpath)
    def tearDown(self):self.tmp.cleanup()

    def test_morphological_retrieval(self):
        self.assertEqual(bm25.normalize_term("courageous"), "courage")
        self.assertEqual(bm25.normalize_term("fearless"), "fear")
        self.assertTrue(bm25.search(self.idx,"Are courageous people fearless?",4))

    def test_canonical_count_and_hashes(self):
        self.assertEqual(self.idx["passage_count"],6)
        self.assertEqual(self.idx["batch_count"],3)
        self.assertEqual(self.idx["input_file_sha256"],bm25.sha(self.source.read_bytes()))
        self.assertEqual(len(bm25.load_index(self.root,self.indexpath)["documents"]),6)

    def test_search_law_cites_only_plato_with_exact_offsets(self):
        hits=bm25.search(self.idx,"Is following an unjust law always justice?",4)
        self.assertGreaterEqual(len(hits),2)
        self.assertTrue(all(x["tradition"]=="PLATO" for x in hits))
        by_id={x["passage_id"]:x for x in self.idx["documents"]}
        for h in hits:
            self.assertEqual(by_id[h["passage_id"]]["text"][h["start_char"]:h["end_char"]],h["excerpt"])
            self.assertIn(h["speaker"]["status"], ("EXPLICIT_PASSAGE_LABEL","UNVERIFIED_OR_MULTIPLE"))

    def test_xenophon_not_retrieved_by_default(self):
        self.assertEqual(bm25.search(self.idx,"Xenophon invented example",4),[])
        self.assertTrue(bm25.search(self.idx,"Xenophon invented example",4,tradition="ALL"))

    def test_index_stale_source_refused(self):
        self.source.write_text(self.source.read_text()+"\n")
        with self.assertRaisesRegex(ValueError,"STALE INDEX"):
            bm25.load_index(self.root,self.indexpath)

    def test_duplicate_passage_rejected(self):
        row=json.loads(self.source.read_text().splitlines()[0])
        row["passages"].append(dict(row["passages"][0]))
        self.source.write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError,"Duplicate canonical passage"):
            bm25.read_batches(self.source)

    def test_wrong_text_hash_rejected(self):
        row=json.loads(self.source.read_text().splitlines()[0])
        row["passages"][0]["text_sha256"]="0"*64
        self.source.write_text(json.dumps(row))
        with self.assertRaisesRegex(ValueError,"text_sha256 mismatch"):
            bm25.read_batches(self.source)

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):bm25.build_index(self.source,self.indexpath)

    def test_valid_citations_and_source_panel(self):
        hits=bm25.search(self.idx,"courage fear",3)
        okay,refs,status=s1.validate_generated("The speaker raises a question about fear. [E1]",hits)
        self.assertTrue(okay,status)
        self.assertEqual(refs,[1])
        panel=s1.cited_display("It concerns courage. [E1]",hits,refs)
        self.assertIn(hits[0]["passage_id"],panel)
        self.assertIn(hits[0]["excerpt"],panel)
        self.assertIn("Internal passage IDs, not Stephanus",panel)

    def test_fabricated_citation_rejected(self):
        hits=bm25.search(self.idx,"courage fear",3)
        for answer in ("A claim. [E99]", "A claim. [3]", "An uncited claim.",
                       "Plato says at 43a. [E1]", "An invented \"ancient quotation\". [E1]",
                       "Socrates personally believed X. [E1]"):
            with self.subTest(answer=answer):self.assertFalse(s1.validate_generated(answer,hits)[0])

    def test_no_result_when_no_terms(self):
        self.assertEqual(bm25.search(self.idx,"the and in of",4),[])

    def test_source_clause_only_change(self):
        prompt=(ROOT/"configs/s0/s0_system_prompt_v0_2.txt").read_text().strip()
        self.assertEqual(prompt.count(s1.S0_SOURCE_CLAUSE),1)
        adapted=prompt.replace(s1.S0_SOURCE_CLAUSE,s1.S1_SOURCE_CLAUSE)
        self.assertEqual(adapted.replace(s1.S1_SOURCE_CLAUSE,s1.S0_SOURCE_CLAUSE),prompt)
        self.assertNotIn("S0 has NO RAG",adapted)
        self.assertIn("NO DAPT, NO persona SFT",adapted)

    def test_full_s0_pins_and_s1_config(self):
        # Verify against the existing canonical frozen policy in the target repo.
        if not (ROOT / s1.s0.POLICY_PATH).is_file():
            self.skipTest("Frozen policy not present in this isolated fixture; present in user repo")
        cfg, adapted, prov = s1.load_context(ROOT)
        self.assertFalse(cfg["use_sft"])
        self.assertEqual(prov["s0_prompt_sha256"], cfg["s0_prompt_sha256"])
        self.assertIn("S1 has access", adapted)
        self.assertEqual(cfg["max_new_tokens"], 384)

if __name__=="__main__":unittest.main()
