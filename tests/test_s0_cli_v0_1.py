import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / 'src/inference/s0_cli_v0_1.py'
spec = importlib.util.spec_from_file_location('s0', MODULE)
s0 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s0)


class FakeTokenizer:
    def apply_chat_template(self, messages, tokenize=False,
                            add_generation_prompt=True, enable_thinking=False):
        return '|'.join(m['role']+':'+m['content'] for m in messages)+'|assistant:'

    def __call__(self, text, add_special_tokens=False):
        return {'input_ids': list(range(len(text)))}


class S0Tests(unittest.TestCase):
    def test_no_history(self):
        _, messages, n, dropped = s0.prepare_prompt(FakeTokenizer(), 'system', [], 'courage?', 300)
        self.assertEqual([m['role'] for m in messages], ['system', 'user'])
        self.assertEqual(dropped, 0)
        self.assertTrue(n > 0)

    def test_oldest_complete_pair_removed(self):
        history = [
            {'role':'user','content':'a'*50},
            {'role':'assistant','content':'b'*50},
            {'role':'user','content':'new'},
            {'role':'assistant','content':'reply'}]
        _, messages, _, dropped = s0.prepare_prompt(FakeTokenizer(), 'persona', history, 'what?', 90)
        self.assertEqual(dropped, 1)
        self.assertNotIn('a'*50, str(messages))
        self.assertEqual(messages[-1]['content'], 'what?')

    def test_alternation_rejected(self):
        with self.assertRaises(ValueError):
            s0.prepare_prompt(FakeTokenizer(), 'persona', [{'role':'assistant','content':'x'}], 'hi', 100)

    def test_no_s0_contamination(self):
        with tempfile.TemporaryDirectory() as td:
            repo = Path(td)
            (repo/'configs/s0').mkdir(parents=True)
            original = Path(__file__).resolve().parents[1]
            cfg = json.loads((original/s0.CONFIG_PATH).read_text())
            (repo/s0.CONFIG_PATH).write_text(json.dumps({**cfg, 'use_dapt':True}))
            (repo/s0.PROMPT_PATH).write_text('A'*300)
            with self.assertRaises(ValueError):
                s0.load_context(repo)

    def test_config_exact_model(self):
        original = Path(__file__).resolve().parents[1]
        cfg,prompt,provenance = s0.load_context(original)
        self.assertFalse(cfg['use_retrieval'])
        self.assertFalse(cfg['use_dapt'])
        self.assertFalse(cfg['use_sft'])
        self.assertEqual(len(provenance['prompt_sha256']),64)
        self.assertEqual(cfg['model_revision'], s0.MODEL_REVISION)


if __name__ == '__main__':
    unittest.main()
