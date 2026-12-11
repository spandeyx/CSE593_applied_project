"""Turn windows: each passage of the frozen index together with the turns around it.

The frozen index holds 3,566 single speaker turns (median 69 characters; a third are under 40, such
as "BOY: Yes."). A short turn has nothing to match, and a long one lacks the question it answers.
Each turn is therefore also represented by a window: the work's name, the `BEFORE` turns before it,
the turn itself and the `AFTER` turns after it, in dialogue order. Neighbours are cut to
`NEIGHBOUR_CHARS` on the side away from the turn; the turn itself is kept whole. The window is used
only for ranking (BM25 and the dense embedder) and is never shown or cited: the cited unit stays the
single turn, with its exact text and offsets.

Passage IDs number the turns of a work consecutively (`<source>__p00001` ...), so the neighbours of
a turn are found by its number (`neighbour`). The window shape (2 before, 1 after) is fixed in
PROTOCOL_v1_0.md section 4.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

BEFORE = 2
AFTER = 1
NEIGHBOUR_CHARS = 300
_ID = re.compile(r"^(?P<source>.+)__p(?P<n>\d{5})$")


def position(passage_id: str) -> tuple[str, int]:
    """(source prefix, turn number) of a passage ID."""
    m = _ID.match(passage_id)
    if not m:
        raise ValueError(f"Not a passage ID: {passage_id!r}")
    return m["source"], int(m["n"])


def neighbour(passage_id: str, delta: int) -> str:
    source, n = position(passage_id)
    return f"{source}__p{n + delta:05d}"


def cut_end(text: str, limit: int) -> str:
    """The last `limit` characters of `text`, starting at a word boundary."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    tail = text[-limit:]
    return tail.split(" ", 1)[1] if " " in tail else tail


def cut_start(text: str, limit: int) -> str:
    """The first `limit` characters of `text`, ending at a word boundary."""
    text = " ".join(text.split())
    if len(text) <= limit:
        return text
    head = text[:limit]
    return head.rsplit(" ", 1)[0] if " " in head else head


@dataclass(frozen=True)
class Window:
    anchor: str  # the passage this window represents
    members: tuple[str, ...]  # passage IDs in dialogue order (the anchor included)
    source_id: str
    text: str  # the indexed text: work name, neighbours (cut) and the whole anchor


def build_windows(
    documents: Iterable[dict], before: int = BEFORE, after: int = AFTER, neighbour_chars: int = NEIGHBOUR_CHARS
) -> list[Window]:
    """One window per passage, in the order of `documents`."""
    docs: Sequence[dict] = list(documents)
    by_id = {d["passage_id"]: d for d in docs}
    windows = []
    for d in docs:
        anchor = d["passage_id"]
        parts = [f"{d['work']}."]
        members = []
        for delta in range(-before, after + 1):
            pid = anchor if delta == 0 else neighbour(anchor, delta)
            other = by_id.get(pid)
            if other is None or other["source_id"] != d["source_id"]:
                continue
            members.append(pid)
            if delta < 0:
                parts.append(cut_end(other["text"], neighbour_chars))
            elif delta > 0:
                parts.append(cut_start(other["text"], neighbour_chars))
            else:
                parts.append(" ".join(other["text"].split()))
        windows.append(Window(anchor, tuple(members), d["source_id"], "\n".join(parts)))
    return windows
