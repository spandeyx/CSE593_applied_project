"""S0 v0.2 non-GPU structural tests. Do not infer dialogue quality from passes."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / 'src/inference/s0_cli_v0_2.py'
spec = importlib.util.spec_from_file_location('s0v02', SRC)
s0 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s0)

class FakeTokenizer:
    def apply_chat_template(self, messages, tokenize=False,
                            add_generation_prompt=True, enable_thinking=False):
        return '|'.join(f"{m['role']}:{m['content']}" for m in messages) + '|assistant:'
    def __call__(self, text, add_special_tokens=False):
        return {'input_ids': list(range(len(text)))}

class S0V02Tests(unittest.TestCase):
    def test_same_model_and_inference_parameters_as_v01(self):
        cfg, _, _ = s0.load_context(ROOT)
        previous = json.loads((ROOT/'configs/s0/s0_config_v0_1.json').read_text()) if (ROOT/'configs/s0/s0_config_v0_1.json').exists() else None
        self.assertEqual(cfg['model_id'], s0.MODEL_ID)
        self.assertEqual(cfg['model_revision'], s0.MODEL_REVISION)
        self.assertEqual(cfg['max_input_tokens'], 4096)
        self.assertEqual(cfg['max_new_tokens'], 384)
        self.assertEqual(cfg['seed'], 20261123)
        self.assertFalse(cfg['do_sample'])
        for key in ('use_retrieval', 'use_dapt', 'use_sft'):
            self.assertFalse(cfg[key])
        if previous:
            for key in ('model_id','model_revision','max_input_tokens','max_new_tokens', 'seed','do_sample','use_retrieval','use_dapt','use_sft'):
                self.assertEqual(cfg[key],previous[key])

    def test_policy_exact_pin(self):
        self.assertEqual(s0.file_hash(ROOT/s0.POLICY_PATH), s0.POLICY_SHA256)
        cfg, _, provenance = s0.load_context(ROOT)
        self.assertEqual(cfg['persona_policy_sha256'], s0.POLICY_SHA256)
        self.assertEqual(len(provenance['prompt_sha256']), 64)

    def test_fails_closed_without_frozen_policy(self):
        with tempfile.TemporaryDirectory() as temp:
            repo=Path(temp)
            (repo/'configs/s0').mkdir(parents=True)
            (repo/s0.CONFIG_PATH).write_bytes((ROOT/s0.CONFIG_PATH).read_bytes())
            (repo/s0.PROMPT_PATH).write_bytes((ROOT/s0.PROMPT_PATH).read_bytes())
            with self.assertRaisesRegex(ValueError,'policy'):
                s0.load_context(repo)

    def test_prompt_is_targeted_not_quote_freeform(self):
        _, prompt, _ = s0.load_context(ROOT)
        for phrase in ('commitments', 'history', 'inconsistency', 'NO RAG',
                       'NO DAPT', 'NO persona SFT', 'not to win an argument'):
            self.assertIn(phrase.lower(),prompt.lower())

    def test_alternating_history_and_pair_dropping(self):
        self.assertRaises(ValueError,s0.prepare_prompt,FakeTokenizer(),'persona',
                          [{'role':'assistant','content':'oops'}],'hello',200)
        history=[{'role':'user','content':'a'*50},{'role':'assistant','content':'b'*50},
                 {'role':'user','content':'next'},{'role':'assistant','content':'reply'}]
        _, messages, _, dropped=s0.prepare_prompt(FakeTokenizer(),'persona',history,'why?',90)
        self.assertEqual(dropped,1)
        self.assertEqual(messages[-1]['content'],'why?')

if __name__=='__main__':
    unittest.main()
