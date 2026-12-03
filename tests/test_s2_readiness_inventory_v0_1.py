from __future__ import annotations
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

CODE = Path(__file__).resolve().parents[1] / 'src/evaluation/s2_readiness_inventory_v0_1.py'
spec = importlib.util.spec_from_file_location('s2_readiness_inventory_v0_1', CODE)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

class ReadinessTests(unittest.TestCase):
    def test_missing_files_are_reported_not_created(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            data=mod.inventory(root)
            self.assertEqual(data['scope'], 'READ_ONLY_SFT_INVENTORY_NOT_A_TRAINING_APPROVAL')
            self.assertFalse((root/'docs/archive/persona_sft_v0.1').exists())
            self.assertIn('src/inference/s0_cli_v0_2.py',data['missing_watch_files'])
    def test_archived_source_is_hashed_without_mutation(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=root/'docs/archive/persona_sft_v0.1/persona_sft_data_spec_v0.1.md'
            p.parent.mkdir(parents=True)
            p.write_text('Example draft only',encoding='utf-8')
            before=p.read_bytes()
            data=mod.inventory(root)
            self.assertEqual(data['files'][p.relative_to(root).as_posix()]['sha256'],mod.sha256_file(p))
            self.assertEqual(p.read_bytes(),before)
    def test_large_file_skips_hash(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            f=root/'example.jsonl'
            f.write_text('x'*50,encoding='utf-8')
            old=mod.HASH_LIMIT_BYTES
            try:
                mod.HASH_LIMIT_BYTES=10
                got=mod.file_record(f,root)
                self.assertIsNone(got['sha256'])
            finally:
                mod.HASH_LIMIT_BYTES=old
    def test_no_gpu_or_training_claim(self):
        with tempfile.TemporaryDirectory() as td:
            data=mod.inventory(Path(td))
            self.assertEqual(data['assessment']['status'],'PENDING_HUMAN_REVIEW_OF_EXISTING_SPEC_AND_DATA')
            self.assertTrue(data['assessment']['no_gpu_used'])

if __name__=='__main__':
    unittest.main()
