import csv
import importlib.util
import tempfile
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / 'src/evaluation/s2_legacy_source_preflight_v0_1.py'
spec = importlib.util.spec_from_file_location('s2_source_preflight', SRC)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.plan = self.root/'source_plan.csv'
        self.normal = self.root/'normalized'
        self.normal.mkdir()
        fields=['source_id','author','work','tradition','persona_sft_role','extraction_mode']
        rows=[]
        for i in range(13):
            role = 'TRAIN_EVIDENCE' if i < 8 else 'SFT_HELDOUT_EVAL_SOURCE' if i < 10 else 'CROSS_TRADITION_REFERENCE_ONLY'
            mode = 'narrative_manual' if i < 3 else 'speaker_label' if i < 10 else 'reference_only'
            rows.append(dict(source_id=f'test_{i}',author='Plato',work=f'work{i}',tradition='Platonic',persona_sft_role=role,extraction_mode=mode))
            if role=='TRAIN_EVIDENCE':
                (self.normal/f'test_{i}.txt').write_text('Socrates speaks here.\n\nAnother paragraph.' if mode=='narrative_manual' else 'CRITO: A question?\nSOCRATES: I am asking another question?\n',encoding='utf-8')
        with self.plan.open('w',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)

    def test_role_counts_and_exclusions(self):
        r=mod.inspect(self.root,self.plan,self.normal)
        self.assertFalse(r['blockers'], r['blockers'])
        self.assertEqual(r['source_counts'], mod.ROLES)
        self.assertEqual(len([x for x in r['sources'] if x['excluded_from_training_bank']]),5)
        self.assertEqual(r['training_examples_created'],0)

    def test_no_outputs_created(self):
        before=set(str(p) for p in self.root.rglob('*'))
        mod.inspect(self.root,self.plan,self.normal)
        self.assertEqual(before,set(str(p) for p in self.root.rglob('*')))

    def test_missing_training_source_blocks(self):
        (self.normal/'test_3.txt').unlink()
        r=mod.inspect(self.root,self.plan,self.normal)
        self.assertIn('BLOCKED',r['status'])
        self.assertTrue(any('test_3' in x for x in r['blockers']))

    def test_missing_socrates_label_blocks(self):
        (self.normal/'test_4.txt').write_text('CRITO: One speech only.',encoding='utf-8')
        r=mod.inspect(self.root,self.plan,self.normal)
        self.assertTrue(any('test_4' in x for x in r['blockers']))

    def test_missing_plan_blocks(self):
        r=mod.inspect(self.root,self.root/'nonexistent.csv',self.normal)
        self.assertIn('BLOCKED',r['status'])

if __name__=='__main__':
    unittest.main()
