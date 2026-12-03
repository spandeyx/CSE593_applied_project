import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'src/evaluation/s1_crito_expansion_contract_audit_v0_1.py'
spec = importlib.util.spec_from_file_location('critoaudit', SCRIPT)
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

class ContractAuditTests(unittest.TestCase):
    def test_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/'sample.txt'; p.write_bytes(b'abc')
            self.assertEqual(m.sha256_file(p),hashlib.sha256(b'abc').hexdigest())
    def test_missing_file_is_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=m.existing_file_info(Path(tmp),'missing.txt','000')
            self.assertFalse(d['exists']);self.assertFalse(d['matches_pin'])
    def test_canonical_summary_counts_and_examples(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'canonical.jsonl'
            p.write_text(json.dumps({'work':'Laches','passages':[{'passage_id':'a','text':'abc'}, {'passage_id':'b','text':'def'}]})+'\n')
            d,examples=m.load_canonical_summary(p)
            self.assertEqual(d['passages'],2)
            self.assertEqual(d['duplicate_id_count'],0)
            self.assertIn('Laches',examples)
    def test_duplicate_ids_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'canonical.jsonl'
            p.write_text(json.dumps({'work':'Laches','passages':[{'passage_id':'a'}, {'passage_id':'a'}]})+'\n')
            d,_=m.load_canonical_summary(p)
            self.assertEqual(d['duplicate_id_count'],1)

if __name__=='__main__':unittest.main()
