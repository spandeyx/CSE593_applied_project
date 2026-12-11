import unittest

from avatar_demo.speech import SentenceChunker, clean_for_speech


class CleanForSpeechTests(unittest.TestCase):
    def test_removes_emphasis_and_code(self):
        self.assertEqual(
            clean_for_speech("Courage is *acting* despite **fear**, not `no_fear`."),
            "Courage is acting despite fear, not no_fear.",
        )

    def test_keeps_underscores_inside_words(self):
        self.assertEqual(clean_for_speech("snake_case and a_b_c stay"), "snake_case and a_b_c stay")

    def test_underscore_emphasis_removed(self):
        self.assertEqual(clean_for_speech("This is _really_ and __very__ true."), "This is really and very true.")

    def test_list_items_become_sentences(self):
        text = "Three points:\n- Courage faces fear\n- Lies erode trust\n1. Ask questions"
        self.assertEqual(clean_for_speech(text), "Three points: Courage faces fear. Lies erode trust. Ask questions.")

    def test_headings_links_and_fences_removed(self):
        text = "## Summary\nSee [the dialogue](http://x.y) here.\n```python\nprint(1)\n```\nDone."
        self.assertEqual(clean_for_speech(text), "Summary See the dialogue here. Done.")

    def test_dashes_become_pauses(self):
        self.assertEqual(clean_for_speech("Not fearlessness—but action."), "Not fearlessness, but action.")

    def test_arithmetic_is_spoken(self):
        self.assertEqual(
            clean_for_speech("A square of side 2 has area 2 * 2 = 4, and (2 \u00d7 4) = 8."),
            "A square of side 2 has area 2 times 2 equals 4, and (2 times 4) equals 8.",
        )
        self.assertEqual(clean_for_speech("Then 4*2*2 makes **16** feet."), "Then 4 times 2 times 2 makes 16 feet.")
        self.assertEqual(clean_for_speech("* 2 apples\n* 3 pears"), "2 apples. 3 pears.")  # list markers

    def test_empty(self):
        self.assertEqual(clean_for_speech("  \n "), "")


class SentenceChunkerTests(unittest.TestCase):
    def stream(self, text, step=3, **kw):
        c = SentenceChunker(**kw)
        out = []
        for i in range(0, len(text), step):
            out += c.feed(text[i : i + step])
        return out + c.flush()

    def test_splits_streamed_text_into_sentences(self):
        text = "Courage is not the absence of fear. It is action despite fear! Do you agree?"
        self.assertEqual(
            self.stream(text), ["Courage is not the absence of fear.", "It is action despite fear!", "Do you agree?"]
        )

    def test_merges_short_fragments(self):
        self.assertEqual(
            self.stream("Yes. That is exactly the point I meant."), ["Yes. That is exactly the point I meant."]
        )

    def test_does_not_split_decimal_numbers(self):
        self.assertEqual(
            self.stream("The value is 3.14 in this example today. Next one here."),
            ["The value is 3.14 in this example today.", "Next one here."],
        )

    def test_handles_closing_quotes_and_paragraphs(self):
        text = 'He asked, "Is virtue knowledge?" Then he paused.\n\nA new paragraph starts here'
        self.assertEqual(
            self.stream(text, step=1),
            ['He asked, "Is virtue knowledge?"', "Then he paused.", "A new paragraph starts here"],
        )

    def test_list_items_are_separate_chunks(self):
        text = "Here is a summary of it:\n- first point is here\n- second point is here"
        self.assertEqual(
            self.stream(text), ["Here is a summary of it:", "- first point is here", "- second point is here"]
        )

    def test_flush_returns_remainder_once(self):
        c = SentenceChunker()
        self.assertEqual(c.feed("No ending punctuation"), [])
        self.assertEqual(c.flush(), ["No ending punctuation"])
        self.assertEqual(c.flush(), [])

    def test_pending_is_text_not_yet_returned(self):
        c = SentenceChunker()
        self.assertEqual(
            c.feed("The first sentence is long enough. And the sec"), ["The first sentence is long enough."]
        )
        self.assertEqual(c.pending, "And the sec")  # the boundary includes the space after the full stop
        c.flush()
        self.assertEqual(c.pending, "")

    def test_first_sentence_may_start_at_a_clause(self):
        text = (
            "If virtue can be taught, then people who lack it must learn it—like music. "
            "Is it, or is it not, a skill we learn?"
        )
        for size in (1, 3, 1000):
            c = SentenceChunker(first_clause_chars=20)
            out = [s for i in range(0, len(text), size) for s in c.feed(text[i : i + size])] + c.flush()
            if size < 1000:  # arriving in one piece, the whole sentence is there already
                self.assertEqual(out[0], "If virtue can be taught,")
                self.assertEqual(out[1], "then people who lack it must learn it—like music.")
            self.assertEqual(out[-1], "Is it, or is it not, a skill we learn?")  # only the first is cut
            self.assertEqual(" ".join(out), text)

    def test_first_clause_must_be_long_enough(self):
        c = SentenceChunker(first_clause_chars=30)
        out = [s for ch in "Yes, but 1,000 men are brave in their own way; are they wise? No. " for s in c.feed(ch)]
        self.assertEqual(out, ["Yes, but 1,000 men are brave in their own way;"])


if __name__ == "__main__":
    unittest.main()
