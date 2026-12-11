"""One model call per user turn: what did the user commit to in this exchange?

The call is separate from the reply, because a model that both argues and records concessions is
biased in its own favour (Persuasio's self-adjudication risk; research report, I-2). It is
incremental: the input is the record's active items (ids, kinds, quotes) and one exchange (the
partner's previous message and the user's reply), never the whole transcript, and the model can
add items, withdraw items and name conflicts, but never rewrite an earlier item.

Decoding is greedy, as for the replies, with `MAX_NEW_TOKENS`. The output must be one JSON object;
`parse` accepts it inside a code fence, takes the first balanced object and checks its shape. A
reply that fails to parse changes nothing and is logged. Whether the content is right is checked
by `commitments.Record.apply`, not here.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from ..backend import Prepared
from .commitments import Commitment

MAX_NEW_TOKENS = 320
MAX_PARTNER_CHARS = 1500

SYSTEM = "\n".join(
    [
        "You keep a record of what the user of a philosophical dialogue has committed to. You read one "
        "exchange: the partner's message and the user's reply. You answer with one JSON object and "
        "nothing else.",
        "",
        "Record only what the USER says or clearly agrees to. Never record what the partner says unless "
        "the user's reply clearly agrees to it.",
        "",
        "Kinds of item:",
        '- "definition": the user says what something is or what a word means.',
        '- "thesis": the user states another view or claim of their own.',
        '- "admission": the user clearly agrees to a statement or question of the partner\'s (for '
        'example "Yes", "I agree", "That\'s right"). Put the statement agreed to in "proposition", the '
        "user's words of agreement in \"quote\", and the partner's exact words that the user agreed to in "
        '"asked".',
        "",
        "For each item:",
        '- "quote": the shortest words, copied exactly from the user\'s reply without any change, that state '
        "the item (a part of the reply, not the whole reply, when a part is enough);",
        '- "proposition": the commitment as one short, plain sentence;',
        '- "asked": for an admission, words copied exactly from the partner\'s message; otherwise "".',
        "",
        'If the user withdraws or changes an item already recorded, put its id in "withdrawn" with the '
        "words of this reply that withdraw it, copied exactly.",
        "Then compare every new item with every item already recorded. If the two cannot both be true, "
        'put the pair in "conflicts": "new" is the position of the new item in your "new" list (0 for the '
        'first), "with" is the recorded id.',
        "Record nothing for questions, greetings or requests. If in doubt, leave it out. Empty lists are fine.",
        "",
        "Answer format:",
        '{"new": [{"kind": "...", "proposition": "...", "quote": "...", "asked": "..."}], "withdrawn": '
        '[{"id": "...", "quote": "..."}], "conflicts": [{"new": 0, "with": "..."}]}',
    ]
)


class Generator(Protocol):
    def prepare(self, system: str, history: list[dict], user: str) -> Prepared: ...

    def generate(self, prepared: Prepared, max_new_tokens: int | None = None) -> dict: ...


def exchange_text(active: list[Commitment], partner: str, user: str, turn: int) -> str:
    lines = ["Already recorded:"]
    for c in active:
        asked = f' (agreeing to: "{c.asked}")' if c.asked else ""
        lines.append(f'{c.id} ({c.kind}, turn {c.turn}): "{c.quote}"{asked}')
    if not active:
        lines.append("(nothing yet)")
    partner = partner.strip() or "(no message: the dialogue starts here)"
    if len(partner) > MAX_PARTNER_CHARS:
        partner = "…" + partner[-MAX_PARTNER_CHARS:]
    lines += [
        "",
        "Partner's message:",
        '"""',
        partner,
        '"""',
        "",
        f"User's reply (turn {turn}):",
        '"""',
        user.strip(),
        '"""',
    ]
    return "\n".join(lines)


def _first_object(text: str) -> str | None:
    start = text.find("{")
    while start >= 0:
        depth, in_string, escape = 0, False, False
        for i in range(start, len(text)):
            ch = text[i]
            if in_string:
                if escape:
                    escape = False
                elif ch == "\\":
                    escape = True
                elif ch == '"':
                    in_string = False
            elif ch == '"':
                in_string = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
        start = text.find("{", start + 1)
    return None


class ParseError(ValueError):
    pass


def _strings(item: Any, keys: tuple[str, ...], where: str) -> dict[str, str]:
    if not isinstance(item, dict):
        raise ParseError(f"{where}: not an object")
    out = {}
    for k in keys:
        v = item.get(k, "")
        if v is None:
            v = ""
        if not isinstance(v, str):
            raise ParseError(f"{where}: {k} is not a string")
        out[k] = v
    return out


def parse(raw: str) -> dict[str, Any]:
    """The extraction's shape: {"new": [...], "withdrawn": [...], "conflicts": [...]} (see SYSTEM)."""
    body = _first_object(raw)
    if body is None:
        raise ParseError("no JSON object")
    try:
        obj = json.loads(body)
    except json.JSONDecodeError as exc:
        raise ParseError(f"invalid JSON: {exc.msg}") from exc
    if not isinstance(obj, dict):
        raise ParseError("not an object")
    lists = {k: obj.get(k) or [] for k in ("new", "withdrawn", "conflicts")}
    for k, v in lists.items():
        if not isinstance(v, list):
            raise ParseError(f"{k} is not a list")
    new = [_strings(x, ("kind", "proposition", "quote", "asked"), f"new[{i}]") for i, x in enumerate(lists["new"])]
    withdrawn = [_strings(x, ("id", "quote"), f"withdrawn[{i}]") for i, x in enumerate(lists["withdrawn"])]
    conflicts = []
    for i, x in enumerate(lists["conflicts"]):
        if not isinstance(x, dict) or not isinstance(x.get("new"), int) or not isinstance(x.get("with"), str):
            raise ParseError(f"conflicts[{i}]: needs an integer 'new' and a string 'with'")
        conflicts.append({"new": x["new"], "with": x["with"]})
    return {"new": new, "withdrawn": withdrawn, "conflicts": conflicts}


@dataclass
class Extraction:
    turn: int
    raw: str = ""
    parsed: dict[str, Any] | None = None
    error: str = ""
    generated_tokens: int = 0
    reached_limit: bool = False
    seconds: float = 0.0
    prompt_sha256: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    def record(self) -> dict[str, Any]:
        return {
            "turn": self.turn,
            "raw": self.raw,
            "parsed": self.parsed,
            "error": self.error,
            "generated_tokens": self.generated_tokens,
            "reached_limit": self.reached_limit,
            "seconds": round(self.seconds, 3),
            "prompt_sha256": self.prompt_sha256,
        }


class Extractor:
    """Runs the extraction call on a backend (the demo's own model)."""

    def __init__(self, backend: Generator, max_new_tokens: int = MAX_NEW_TOKENS):
        self.backend = backend
        self.max_new_tokens = max_new_tokens

    def __call__(self, active: list[Commitment], partner: str, user: str, turn: int) -> Extraction:
        out = Extraction(turn=turn)
        t0 = time.monotonic()
        try:
            prepared = self.backend.prepare(SYSTEM, [], exchange_text(active, partner, user, turn))
            out.prompt_sha256 = prepared.prompt_sha256
            gen = self.backend.generate(prepared, max_new_tokens=self.max_new_tokens)
            out.raw = (gen.get("raw") or "").strip()
            out.generated_tokens = int(gen.get("generated_tokens", 0))
            out.reached_limit = bool(gen.get("generation_reached_limit"))
            out.parsed = parse(out.raw)
        except ParseError as exc:
            out.error = f"parse: {exc}"
        except Exception as exc:  # noqa: BLE001 - a failed extraction must never break the conversation
            out.error = f"{type(exc).__name__}: {exc}"[:500]
        out.seconds = time.monotonic() - t0
        return out
