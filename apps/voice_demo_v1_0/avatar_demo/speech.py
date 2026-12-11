"""Text utilities for spoken output (pure functions, no model dependencies).

- `clean_for_speech` removes Markdown and other markup that a text-to-speech
  voice would read aloud badly.
- `SentenceChunker` turns a stream of text fragments into complete sentences,
  so speech can start after the first sentence instead of the full answer.
"""

from __future__ import annotations

import re

_FENCE = re.compile(r"```.*?```", re.S)
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s*", re.M)
_BULLET = re.compile(r"^\s*(?:[-*•+]|\d+[.)])\s+", re.M)
_EMPHASIS = re.compile(r"(\*\*|\*|`)(?=\S)(.+?)(?<=\S)\1")
# Underscore emphasis only at word edges, so snake_case words survive.
_UNDERSCORE_EMPHASIS = re.compile(r"(?<!\w)(__|_)(?=\S)(.+?)(?<=\S)\1(?!\w)")
_LEFTOVER = re.compile(r"[*`#>|]+|(?<!\w)_+|_+(?!\w)")
_SPACES = re.compile(r"[ \t]+")
# Arithmetic is spoken, not stripped as markup: "2 * 2 = 4" -> "2 times 2 equals 4". Only between
# numbers (or brackets), so emphasis and list markers are unaffected. \u00d7 is the multiplication sign.
_TIMES = re.compile(r"(?<=[\d)])\s*[*\u00d7]\s*(?=[\d(])")
_EQUALS = re.compile(r"(?<=[\d)])\s*=\s*(?=[\d(])")


def clean_for_speech(text: str) -> str:
    """Plain spoken text: no Markdown, one paragraph, list items as sentences."""
    t = _FENCE.sub(" ", text)
    t = _LINK.sub(r"\1", t)
    t = _HEADING.sub("", t)
    lines = []
    for line in t.splitlines():
        is_item = bool(_BULLET.match(line))
        line = _BULLET.sub("", line).strip()
        if not line:
            continue
        if is_item and line[-1] not in ".!?:;":
            line += "."
        lines.append(line)
    t = " ".join(lines)
    t = _TIMES.sub(" times ", t)
    t = _EQUALS.sub(" equals ", t)
    for _ in range(2):  # nested emphasis such as ***word***
        t = _EMPHASIS.sub(r"\2", t)
        t = _UNDERSCORE_EMPHASIS.sub(r"\2", t)
    t = _LEFTOVER.sub("", t)
    t = t.replace("—", ", ").replace("–", ", ")  # noqa: RUF001 - em and en dashes become spoken pauses
    t = re.sub(r"\s+([,.;:!?])", r"\1", t)
    t = re.sub(r",\s*,", ",", t)
    return _SPACES.sub(" ", t).strip()


# Curly quotes are intentional: the model emits them after sentence ends.
_BOUNDARY = re.compile(r'[.!?…]["”’)\]]*\s+|\n\s*\n|\n(?=\s*(?:[-*•+]|\d+[.)])\s)')  # noqa: RUF001


# A place inside a sentence where a voice can pause: after a comma, semicolon or colon, or at a dash.
_CLAUSE = re.compile(r'[,;:]["”’)\]]*\s+|\s*—\s*')  # noqa: RUF001


class SentenceChunker:
    """Accumulates streamed text and yields complete sentences.

    A sentence is complete at sentence-ending punctuation followed by
    whitespace, at a blank line, or before a list item. Blank lines and list
    items are hard boundaries. At punctuation boundaries, fragments shorter
    than `min_chars` ("Yes.") are merged with the next sentence to avoid
    choppy speech. Call `flush()` at the end of the stream for the remainder.

    `first_clause_chars`: the very first sentence may be cut once, at the first
    clause end after at least this many characters, so that the voice starts
    sooner. Later sentences stay whole.
    """

    def __init__(self, min_chars: int = 20, first_clause_chars: int | None = None):
        self.min_chars = min_chars
        self._first_clause = first_clause_chars
        self._buf = ""

    def feed(self, fragment: str) -> list[str]:
        self._buf += fragment
        out: list[str] = []
        start = 0
        for m in _BOUNDARY.finditer(self._buf):
            candidate = self._buf[start : m.end()].strip()
            hard = "\n" in m.group(0)
            if candidate and (hard or len(candidate) >= self.min_chars):
                out.append(candidate)
                start = m.end()
        self._buf = self._buf[start:]
        if out:
            self._first_clause = None
        elif self._first_clause is not None:
            for m in _CLAUSE.finditer(self._buf):
                # A match at the very end may still grow (more spaces, a closing quote): wait for the next fragment.
                if m.end() < len(self._buf) and len(self._buf[: m.end()].strip()) >= self._first_clause:
                    out.append(self._buf[: m.end()].strip())
                    self._buf = self._buf[m.end() :]
                    self._first_clause = None
                    break
        return out

    @property
    def pending(self) -> str:
        """Text received but not yet returned as a sentence."""
        return self._buf

    def flush(self) -> list[str]:
        rest, self._buf = self._buf.strip(), ""
        return [rest] if rest else []
