"""web/captions.js (text that follows the voice), run in macOS's own JavaScript engine."""

import itertools
import json
import shutil
import subprocess
import unittest

from avatar_demo.server import WEB_DIR
from avatar_demo.speech import SentenceChunker, clean_for_speech

ANSWER = (
    "If **virtue** can be taught—like music—then who teaches it? "
    "A square of side 2 has area 2 * 2 = 4, does it not? "
    "“Not *everyone* agrees,” said Meno’s friend: isn't that so?"  # noqa: RUF001 - as the model writes it
)


@unittest.skipUnless(shutil.which("osascript"), "needs macOS")
class CaptionTests(unittest.TestCase):
    def run_js(self, body):
        source = (WEB_DIR / "captions.js").read_text(encoding="utf-8")
        script = f"{source}\nJSON.stringify((() => {{ const out = []; {body} }})())"
        r = subprocess.run(
            ["osascript", "-l", "JavaScript", "-"], input=script, capture_output=True, text=True, timeout=30
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def spoken(self):
        c = SentenceChunker(first_clause_chars=30)
        parts = [s for ch in ANSWER for s in c.feed(ch)] + c.flush()
        return [clean_for_speech(p) for p in parts]

    def test_each_spoken_part_shows_its_own_text(self):
        spoken = self.spoken()
        shown = self.run_js(
            f"const c = new Captions.Caption((t) => out.push(t)); c.add({json.dumps(ANSWER)});"
            f"for (const s of {json.dumps(spoken)}) c.reveal(c.place(s).end); return out;"
        )
        self.assertEqual(len(shown), len(spoken))
        self.assertEqual(shown[0], "If **virtue** can be taught—like music—")
        self.assertEqual(shown[1], "If **virtue** can be taught—like music—then who teaches it?")
        self.assertEqual(shown[-1], ANSWER)  # found again after the arithmetic, which is spoken in other words

    def test_text_grows_by_whole_words_and_never_shrinks(self):
        shown = self.run_js(
            f"const c = new Captions.Caption((t) => out.push(t)); c.add({json.dumps(ANSWER)});"
            "for (let n = 0; n <= 400; n++) c.reveal(n); c.reveal(3); return out;"
        )
        self.assertEqual(shown[-1], ANSWER)
        for a, b in itertools.pairwise(shown):
            self.assertTrue(b.startswith(a) and len(b) > len(a))
        for text in shown[:-1]:  # never cut inside a word
            self.assertFalse(text[-1].isalnum() and ANSWER[len(text)].isalnum(), text[-12:])

    def test_words_are_shown_when_they_start(self):
        timing = {"words": ["What", "is", "courage", "?"], "wtimes": [100, 400, 600, 1300]}
        counts = self.run_js(
            f"const t = {json.dumps(timing)}; const s = 'What is courage?';"
            "return [-50, 0, 100, 450, 700, 1400, 1500].map((ms) => Captions.heard(s, t, 1500, ms))"
            ".concat([0, 750, 1500].map((ms) => Captions.heard(s, null, 1500, ms)));"
        )
        self.assertEqual(counts, [0, 0, 4, 6, 13, 13, 13, 0, 7, 13])

    def test_release_shows_everything_once_and_then_text_as_it_arrives(self):
        self.assertEqual(
            self.run_js(
                "const c = new Captions.Caption((t) => out.push(t)); c.add('One two');"
                "c.onRelease = () => out.push('!'); c.release(); c.release(); c.add(' three'); c.reveal(1); return out;"
            ),
            ["One two", "!", "One two three"],
        )

    def test_release_before_any_text_shows_nothing(self):
        # A status line ("Searching Plato's dialogues …") must not be replaced by an empty answer.
        self.assertEqual(
            self.run_js(
                "const c = new Captions.Caption((t) => out.push(t)); const p = c.place('Let me check the dialogues.');"
                "c.reveal(p.end); c.release(); return out;"
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
