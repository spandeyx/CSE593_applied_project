import unittest
from pathlib import Path

from avatar_demo.style_check import answer_metrics, markdown_report, output_paths, summarize


class AnswerMetricsTests(unittest.TestCase):
    def test_counts_words_sentences_and_questions(self):
        m = answer_metrics("Justice is not obedience. What makes a law good? Think about that.")
        self.assertEqual((m["words"], m["sentences"], m["questions"]), (12, 3, 1))
        self.assertFalse(m["ends_with_question"])
        self.assertFalse(m["markdown"])

    def test_question_inside_closing_quote_counts(self):
        m = answer_metrics("You asked, “is it ever just?”")
        self.assertEqual(m["questions"], 1)
        self.assertTrue(m["ends_with_question"])

    def test_markdown_is_detected(self):
        for text in ("- a point", "1. first", "Some **bold** text.", "Plato's *Republic* says", "# Heading"):
            self.assertTrue(answer_metrics(text)["markdown"], text)
        self.assertFalse(answer_metrics("A plain sentence - with a dash.")["markdown"])
        self.assertFalse(answer_metrics("Two times 3 * 4 is not 2 * 6 here.")["markdown"])


class SummarizeTests(unittest.TestCase):
    def row(self, status="OK", words=10, questions=1, markdown=False, first=1.0, total=2.0, tokens=20):
        return {
            "status": status,
            "words": words,
            "questions": questions,
            "ends_with_question": questions > 0,
            "markdown": markdown,
            "first_sentence_seconds": first,
            "total_seconds": total,
            "generated_tokens": tokens,
        }

    def test_fallbacks_are_excluded_and_counts_are_correct(self):
        rows = [
            self.row(words=10, questions=1),
            self.row(status="LIMIT", words=30, questions=2, markdown=True),
            self.row(status="EMPTY_INPUT", words=99, questions=5),
        ]
        s = summarize(rows)
        self.assertEqual((s["turns"], s["answered"]), (3, 2))
        self.assertEqual((s["median_words"], s["max_words"]), (20, 30))
        self.assertEqual(s["answers_with_at_most_one_question"], 1)
        self.assertEqual(s["answers_ending_with_question"], 2)
        self.assertEqual((s["answers_with_markdown"], s["limit_truncated"]), (1, 1))

    def test_empty_input_gives_none_medians(self):
        s = summarize([])
        self.assertIsNone(s["median_words"])
        self.assertIsNone(s["max_words"])


class ReportTests(unittest.TestCase):
    def test_output_paths_keep_dotted_script_names(self):
        j, m = output_paths(Path("out"), Path("set.v2.json"), "20261201T000000Z")
        self.assertEqual(j, Path("out/style_check_set.v2_20261201T000000Z.json"))
        self.assertEqual(m, Path("out/style_check_set.v2_20261201T000000Z.md"))
        self.assertNotEqual(j, m)

    def test_multiline_answer_is_fully_quoted(self):
        row = {
            "turn": 1,
            "user": "Q?",
            "status": "OK",
            "answer": "Line one.\nLine two?",
            "words": 4,
            "questions": 1,
            "first_sentence_seconds": 1.0,
            "total_seconds": 2.0,
        }
        result = {
            "time": "T",
            "script": "s.json",
            "device": "cpu",
            "summary": {"voice": {"turns": 1}},
            "rows": {"voice": [row]},
        }
        report = markdown_report(result)
        self.assertIn("> Line one.\n> Line two?", report)


if __name__ == "__main__":
    unittest.main()
