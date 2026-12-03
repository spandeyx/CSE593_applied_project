import unittest

from fakes import FakeTokenizer

from avatar_demo.backend import InputBudgetError, build_prompt, reached_limit

SYSTEM = "You are a careful dialogue partner."


def pairs(n):
    h = []
    for i in range(n):
        h += [
            {"role": "user", "content": f"question number {i} " + "word " * 20},
            {"role": "assistant", "content": f"answer number {i} " + "word " * 20},
        ]
    return h


class BuildPromptTests(unittest.TestCase):
    def test_fits_without_dropping_and_uses_generation_prompt(self):
        p = build_prompt(FakeTokenizer(), SYSTEM, pairs(2), "What is courage?", 1000)
        self.assertEqual(p.dropped_oldest_pairs, 0)
        self.assertTrue(p.prompt.endswith("<|im_start|>assistant\n"))
        self.assertEqual(p.input_tokens, len(p.input_ids))
        self.assertEqual(len(p.messages), 1 + 4 + 1)
        self.assertEqual(len(p.prompt_sha256), 64)

    def test_requests_no_thinking_block(self):
        tok = FakeTokenizer()
        build_prompt(tok, SYSTEM, [], "Hi", 1000)
        self.assertEqual(tok.calls[-1], {"enable_thinking": False})

    def test_falls_back_when_template_rejects_enable_thinking(self):
        p = build_prompt(FakeTokenizer(accept_enable_thinking=False), SYSTEM, [], "Hi", 1000)
        self.assertIn("Hi", p.prompt)

    def test_drops_oldest_complete_pairs_until_fit(self):
        tok = FakeTokenizer()
        full = build_prompt(tok, SYSTEM, pairs(4), "Final question?", 10_000)
        limit = full.input_tokens - 30  # forces dropping at least one 46-token pair
        p = build_prompt(tok, SYSTEM, pairs(4), "Final question?", limit)
        self.assertGreaterEqual(p.dropped_oldest_pairs, 1)
        self.assertLessEqual(p.input_tokens, limit)
        kept = p.messages[1:-1]
        self.assertEqual(len(kept) % 2, 0)
        self.assertTrue(kept[0]["content"].startswith(f"question number {p.dropped_oldest_pairs} "))
        self.assertEqual(p.messages[-1], {"role": "user", "content": "Final question?"})

    def test_raises_when_current_turn_alone_is_too_long(self):
        with self.assertRaises(InputBudgetError):
            build_prompt(FakeTokenizer(), SYSTEM, pairs(3), "word " * 500, 100)

    def test_rejects_malformed_history(self):
        with self.assertRaises(ValueError):
            build_prompt(FakeTokenizer(), SYSTEM, [{"role": "user", "content": "only half a pair"}], "Hi", 1000)
        with self.assertRaises(ValueError):
            build_prompt(
                FakeTokenizer(),
                SYSTEM,
                [{"role": "assistant", "content": "a"}, {"role": "user", "content": "b"}],
                "Hi",
                1000,
            )


class ReachedLimitTests(unittest.TestCase):
    def test_below_limit_is_not_truncated(self):
        self.assertFalse(reached_limit([5, 6, 0], 384, {0}))

    def test_eos_exactly_at_limit_is_not_truncated(self):
        self.assertFalse(reached_limit([5] * 383 + [0], 384, {0}))

    def test_limit_without_eos_is_truncated(self):
        self.assertTrue(reached_limit([5] * 384, 384, {0}))


if __name__ == "__main__":
    unittest.main()
