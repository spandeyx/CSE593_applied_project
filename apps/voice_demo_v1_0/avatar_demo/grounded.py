"""Plato's texts (grounded mode): the S1 system of the S0-S4 comparison, run on the demo's model.

S1 is Qwen3-4B-Instruct-2507 with retrieval over Jowett's Plato (nine dialogues) and the grounded
response policy v1.1 (experiments/s1_s3/integration_v1_1). The comparison produced every S1 turn
with `integration_v1_1.handle(ctx, backend, history, question, "auto")`. This module calls that
same function on the same frozen code, imported from the repository and checked against its
SHA-256 pins, with:

- the frozen `Context` (legacy code pins, retrieval index, source registry, grounded system
  prompt). Its S3 adapter check is skipped: S1 uses no adapter, and the S3 adapter is not on this
  computer;
- the demo's loaded model behind the frozen backend protocol: same model and revision, chat
  template and prompt trimming (tests/test_grounded.py compares the prompts with the research
  code), greedy decoding, 384 new tokens, 4,096 input tokens, and the frozen token-limit flag.
  Generation can be stopped by the user, which the research backend could not.

Retrieval, prompts, the retry, fallbacks and the history rule are the frozen code. The checks are
the frozen ones (policy "exact") or, by default, the frozen ones with three known false positives
corrected (policy "corrected", demo_checks.py). This module adds:

- `route`: S1's own routing (frozen), plus two demo rules: a question naming a text the index does
  not hold gets an honest message (`NOT_INDEXED`), and a question naming a speaker of the indexed
  dialogues counts as a source question;
- presentation: friendlier wording of the frozen decline messages, the passages an answer cites and
  the passages found when it declines. The history keeps the frozen texts, so later turns see
  exactly what S1 would.

Differences from the comparison run: an Apple GPU instead of an NVIDIA A100 (greedy decoding can
pick different tokens on different hardware), and the demo's session safeguards (input checks,
history cap).
"""

from __future__ import annotations

import hashlib
import importlib
import re
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any, Protocol

from .backend import InputBudgetError, Prepared
from .config import DemoConfig
from .demo_checks import DemoChecks, corrected_handle
from .speech import clean_for_speech

INTEGRATION_V1_0_REL = "experiments/s1_s3/integration_v1_0/videoavatar_s1_s3_integration_v1_0/runtime"
INTEGRATION_V1_1_REL = "experiments/s1_s3/integration_v1_1/videoavatar_s1_s3_integration_v1_1/runtime"
# Pinned by the comparison (experiments/comparison/v1_2/.../runtime/comparison_spec_v1_2.json).
POLICY_V1_1_SHA256 = "f9ed39a969cd9b3ecf467db65b79b5924ed83476acb4ab1a81b7131d45f2c707"

ANSWER_STATUSES = ("GROUNDED_CANDIDATE", "INQUIRY_CANDIDATE", "PARTIAL_GROUNDED")
FALLBACK_STATUS = "EVIDENCE_ONLY_FALLBACK"
LIMITED_PREFIX = "LIMITED EVIDENCE:"
LIMITED_SPOKEN = "The available evidence is limited."  # the frozen `speech` wording

# The frozen decline messages (integration v1.0 `run_turn`, policy v1.1) and what the page shows instead.
FROZEN_WITH_PASSAGES = (
    "I could not establish a sufficiently supported answer from these excerpts. I can show the retrieved "
    "passages, but I should not present an unverified interpretation as established."
)
FROZEN_NO_EVIDENCE = (
    "I do not have sufficient verified source evidence for that question. Could you narrow the inquiry?"
)
FROZEN_AMBIGUOUS = "The source reference is ambiguous. Which dialogue or author do you mean?"


class GroundedUnavailable(RuntimeError):
    """The frozen grounded runtime cannot be loaded (missing files or a pin mismatch)."""


class GroundedCancelled(Exception):
    """The user stopped a grounded turn."""


class StreamingBackend(Protocol):
    def prepare(self, system: str, history: list[dict], user: str) -> Prepared: ...

    def stream(
        self,
        prepared: Prepared,
        on_text: Callable[[str], None],
        cancel: threading.Event | None = None,
        max_new_tokens: int | None = None,
    ) -> dict: ...


@dataclass
class GroundedTurn:
    """One grounded turn: the frozen record and what the page shows and speaks."""

    status: str  # the frozen status (ANSWER_STATUSES or EVIDENCE_ONLY_FALLBACK)
    mode: str  # "source" or "inquiry"
    answer: str  # shown: the accepted answer with its [E1] markers, or the decline message
    speech: str  # spoken: no markers, no Markdown
    history: list[dict]  # the conversation after this turn, by the frozen rule
    sources: list[dict] = field(default_factory=list)  # passages the answer cites
    passages: list[dict] = field(default_factory=list)  # passages found for a declined source question
    source_cards: list[dict] = field(default_factory=list)  # `sources` or `passages` in context, for the page
    record: dict = field(default_factory=dict, repr=False)  # the frozen turn record, for the session log
    elapsed_seconds: float = 0.0

    @property
    def is_answer(self) -> bool:
        return self.status in ANSWER_STATUSES


class Engine(Protocol):
    works: tuple[str, ...]

    def route(self, history: list[dict], question: str) -> Route: ...

    def turn(
        self, history: list[dict], question: str, cancel: threading.Event | None = None, mode: str = "auto"
    ) -> GroundedTurn: ...


def _ignore_text(fragment: str) -> None:
    """Grounded answers are shown only after the checks, so streamed text is not used."""


class FrozenProtocolBackend:
    """The demo backend behind the frozen integration protocol: `prepare` and `generate` return dicts.

    Matches the research `HFBackend` (integration_runtime.py): the same record keys, the frozen
    token budget and the frozen token-limit flag (`generated_tokens >= max_new_tokens`).
    """

    def __init__(
        self, backend: StreamingBackend, core: ModuleType, max_new_tokens: int, cancel: threading.Event | None = None
    ):
        self.backend = backend
        self.core = core
        self.max_new_tokens = max_new_tokens
        self.cancel = cancel

    def _check_cancel(self) -> None:
        if self.cancel is not None and self.cancel.is_set():
            raise GroundedCancelled

    def prepare(self, system: str, history: list[dict], payload: str) -> dict[str, Any]:
        self._check_cancel()
        try:
            p = self.backend.prepare(system, history, payload)
        except InputBudgetError as exc:
            raise self.core.InputBudgetError(str(exc)) from exc
        return {
            "prompt": p.prompt,
            "input_tokens": p.input_tokens,
            "dropped_oldest_pairs": p.dropped_oldest_pairs,
            "prompt_sha256": p.prompt_sha256,
            "_prepared": p,
        }

    def generate(self, prepared: dict[str, Any]) -> dict[str, Any]:
        self._check_cancel()
        out = self.backend.stream(prepared["_prepared"], _ignore_text, self.cancel, max_new_tokens=self.max_new_tokens)
        if out.get("cancelled") or (self.cancel is not None and self.cancel.is_set()):
            raise GroundedCancelled
        generated = int(out["generated_tokens"])
        return {
            "raw": out["raw"],
            "generated_tokens": generated,
            "generation_reached_limit": generated >= self.max_new_tokens,
            "elapsed_seconds": out["elapsed_seconds"],
        }


# ------------------------------------------------------------ presentation
def _speaker(hit: dict) -> str:
    speaker = hit.get("speaker") or {}
    if speaker.get("status") == "EXPLICIT_PASSAGE_LABEL" and speaker.get("label"):
        return str(speaker["label"])
    return ""


def passage_view(hit: dict, index_by_id: dict | None = None) -> dict[str, Any]:
    """A passage for the page: work, speaker (only when the passage labels it), the exact excerpt, ID.

    `cut_start` / `cut_end`: the excerpt begins after the passage's start or ends before its end
    (S1's excerpts are windows of at most 900 characters), so the page marks the cut.
    """
    view: dict[str, Any] = {
        "work": str(hit["work"]),
        "speaker": _speaker(hit),
        "excerpt": str(hit["excerpt"]),
        "passage_id": str(hit["passage_id"]),
        "cut_start": False,
        "cut_end": False,
    }
    if hit.get("marker"):
        view["marker"] = str(hit["marker"])
    document = (index_by_id or {}).get(hit["passage_id"])
    if document is not None and isinstance(hit.get("start_char"), int) and isinstance(hit.get("end_char"), int):
        view["cut_start"] = hit["start_char"] > 0
        view["cut_end"] = hit["end_char"] < len(document["text"])
    return view


# Passages are single speaker turns (a third are under 40 characters, such as "BOY: Yes."), so the
# page shows each cited passage inside its exchange: nearby passages are merged into one card, with
# the passages between them, and a short first passage gets the one before it. Those added passages
# are context, marked as such; only the passages the answer cites (or, after a decline, that S1
# found) are evidence.
GROUP_GAP = 4  # passages of the same work at most this far apart share a card
GROUP_MAX_LINES = 14  # a card never grows beyond this many passages
SHORT_PASSAGE = 120  # characters: a shorter first passage gets the passage before it as context
CONTEXT_CHARS = 400  # a longer context passage is shortened (start kept, or end kept before a card)
_PASSAGE_NUMBER = re.compile(r"^(?P<source>.+)__p(?P<n>\d+)$")


def _position(passage_id: str) -> tuple[str, int] | None:
    m = _PASSAGE_NUMBER.match(passage_id)
    return (m["source"], int(m["n"])) if m else None


def _context_line(document: dict, keep: str) -> dict[str, Any]:
    text = str(document["text"])
    cut_start = cut_end = False
    if len(text) > CONTEXT_CHARS:
        if keep == "end":
            text, cut_start = text[-CONTEXT_CHARS:].split(" ", 1)[-1], True
        else:
            text, cut_end = text[:CONTEXT_CHARS].rsplit(" ", 1)[0], True
    return {
        "role": "context",
        "passage_id": str(document["passage_id"]),
        "text": text,
        "cut_start": cut_start,
        "cut_end": cut_end,
    }


def group_passages(views: list[dict], index_by_id: dict | None, role: str) -> list[dict[str, Any]]:
    """Cards for the page: the passages in `views` (role "cited" or "found") in dialogue order,
    nearby ones merged, with the passages between them and before a short first one as context."""
    index_by_id = index_by_id or {}
    placed = []
    for view in views:
        pos = _position(view["passage_id"])
        placed.append((pos, view))
    known = sorted(
        ((p, v) for p, v in placed if p is not None and v["passage_id"] in index_by_id), key=lambda pv: pv[0]
    )
    unknown = [v for p, v in placed if p is None or v["passage_id"] not in index_by_id]
    runs: list[list[tuple[tuple[str, int], dict]]] = []
    for pos, view in known:
        if runs:
            last = runs[-1]
            (src, first_n), (_, last_n) = last[0][0], last[-1][0]
            if pos[0] == src and pos[1] - last_n <= GROUP_GAP and pos[1] - first_n < GROUP_MAX_LINES:
                last.append((pos, view))
                continue
        runs.append([(pos, view)])
    cards = []
    shown: set[str] = set()  # a context line never repeats a line of an earlier card
    for run in runs:
        src, first_n = run[0][0]
        last_n = run[-1][0][1]
        by_n: dict[int, list[dict]] = {}
        for (_, n), view in run:
            by_n.setdefault(n, []).append(view)
        lines = []
        before = index_by_id.get(f"{src}__p{first_n - 1:05d}")
        if before is not None and before["passage_id"] not in shown and len(run[0][1]["excerpt"]) < SHORT_PASSAGE:
            lines.append(_context_line(before, "end"))
        for n in range(first_n, last_n + 1):
            if n in by_n:
                for view in by_n[n]:
                    lines.append(
                        {
                            "role": role,
                            "passage_id": view["passage_id"],
                            "text": view["excerpt"],
                            "cut_start": view["cut_start"],
                            "cut_end": view["cut_end"],
                            **({"marker": view["marker"]} if view.get("marker") else {}),
                        }
                    )
            elif (doc := index_by_id.get(f"{src}__p{n:05d}")) is not None:
                lines.append(_context_line(doc, "start"))
        shown.update(line["passage_id"] for line in lines)
        cards.append({"work": run[0][1]["work"], "lines": lines})
    for view in unknown:
        line = {
            "role": role,
            "passage_id": view["passage_id"],
            "text": view["excerpt"],
            "cut_start": view["cut_start"],
            "cut_end": view["cut_end"],
        }
        if view.get("marker"):
            line["marker"] = view["marker"]
        cards.append({"work": view["work"], "lines": [line]})
    return cards


def decline_messages(works: tuple[str, ...], inquiry_fallback: str) -> dict[str, str]:
    """Frozen decline message -> what the page shows and speaks instead (same meaning, plainer words)."""
    return {
        FROZEN_WITH_PASSAGES: (
            "I found passages that may be relevant, but I could not write an answer that passes my source "
            "checks. You can read the passages below."
        ),
        FROZEN_NO_EVIDENCE: (
            f"I found no passage that supports an answer. The dialogues I can search are {listed(works)}. "
            "Could you narrow the question?"
        ),
        inquiry_fallback: "I could not give an answer that passed my checks. Could you rephrase the question?",
        FROZEN_AMBIGUOUS: FROZEN_AMBIGUOUS,
    }


def listed(names: tuple[str, ...] | list[str]) -> str:
    """'A', 'A and B', 'A, B and C'."""
    names = list(names)
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


# ------------------------------------------------------------------ routing
# Works and authors people ask about that the index does not hold. A question that names one (and no
# indexed work) gets an honest message instead of an answer built from other dialogues. Case-sensitive
# whole words: "Laws", "Sophist", "Statesman", "Critias" and "Menexenus" are left out because they are
# also ordinary words or speakers in the indexed dialogues (the Laws speak in the Crito).
NOT_INDEXED = {
    "Republic": "the Republic",
    "Phaedo": "the Phaedo",
    "Symposium": "the Symposium",
    "Phaedrus": "the Phaedrus",
    "Theaetetus": "the Theaetetus",
    "Timaeus": "the Timaeus",
    "Ion": "the Ion",
    "Euthydemus": "the Euthydemus",
    "Parmenides": "the Parmenides",
    "Philebus": "the Philebus",
    "Cratylus": "the Cratylus",
    "Memorabilia": "the Memorabilia",
    "Nicomachean Ethics": "the Nicomachean Ethics",
    "Xenophon": "Xenophon's writings",  # an author: named at all, the question is about texts not indexed
}
NOT_INDEXED_AUTHORS = ("Xenophon",)
# Speakers of the nine indexed dialogues that S1's routing does not name (policy v1.1 lists them in
# SOURCE_REFERENCE). Case-sensitive: "lysis" and "meno" are not names in lower case.
_SPEAKER = re.compile(r"\b(?:Nicias|Polus|Callicles|Critias|Lysimachus|Melesias|Menexenus|Anytus|Meletus|Chaerephon)\b")
_NOT_INDEXED = re.compile(r"\b(" + "|".join(re.escape(k) for k in NOT_INDEXED) + r")\b")


@dataclass(frozen=True)
class Route:
    """How Sources mode answers one turn.

    kind: "inquiry" (plain reasoning: the S0 answer), "source" (the grounded S1 answer) or
    "not_indexed" (the question names a text the index does not hold). `rule` says why.
    """

    kind: str
    rule: str
    not_indexed: tuple[str, ...] = ()


def _not_indexed_names(names: tuple[str, ...]) -> tuple[str, str, str]:
    shown = [NOT_INDEXED[n] for n in names]
    shown[0] = shown[0][0].upper() + shown[0][1:]
    single = len(shown) == 1 and not shown[0].endswith("writings")
    return listed(shown), "is" if single else "are", "that text" if single else "those texts"


def not_indexed_note(names: tuple[str, ...]) -> str:
    """Under a plain answer to a question about texts the index does not hold."""
    shown, verb, it = _not_indexed_names(names)
    return f"{shown} {verb} not among the dialogues I can search, so this answer is not checked against {it}."


def not_indexed_message(names: tuple[str, ...], works: tuple[str, ...]) -> str:
    """The honest answer to a question about texts the index does not hold."""
    shown, verb, it = _not_indexed_names(names)
    return (
        f"The dialogues I can search are {listed(works)}. {shown} {verb} not among them, so I cannot answer from "
        f"{it}. You could ask about one of these dialogues instead."
    )


def present(
    record: dict,
    history: list[dict],
    core: ModuleType,
    declines: dict[str, str],
    elapsed: float = 0.0,
    index_by_id: dict | None = None,
) -> GroundedTurn:
    """The page's view of a frozen turn record. The record itself is not changed."""
    status = record["status"]
    if status in ANSWER_STATUSES:
        frozen = record["answer_text"]
        shown = LIMITED_SPOKEN + frozen[len(LIMITED_PREFIX) :] if frozen.startswith(LIMITED_PREFIX) else frozen
        sources = [passage_view(h, index_by_id) for h in record["citations"]]
        return GroundedTurn(
            status=status,
            mode=record["mode"],
            answer=shown,
            speech=clean_for_speech(core.speech(frozen)),
            history=history,
            sources=sources,
            source_cards=group_passages(sources, index_by_id, "cited"),
            record=record,
            elapsed_seconds=elapsed,
        )
    if status != FALLBACK_STATUS:
        raise ValueError(f"Unexpected grounded status: {status}")
    text = declines.get(record["answer_text"], record["answer_text"])
    found = [passage_view(h, index_by_id) for h in record["retrieved_evidence_not_claim_certified"]]
    return GroundedTurn(
        status=status,
        mode=record["mode"],
        answer=text,
        speech=clean_for_speech(text),
        history=history,
        passages=found,
        source_cards=group_passages(found, index_by_id, "found"),
        record=record,
        elapsed_seconds=elapsed,
    )


# ------------------------------------------------------------------ loading
def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_frozen_modules(repo_root: Path) -> tuple[ModuleType, ModuleType, ModuleType]:
    """Import the frozen integration v1.0 modules and policy v1.1 from the repository, pins checked."""
    v10_dir = (Path(repo_root) / INTEGRATION_V1_0_REL).resolve()
    v11_dir = (Path(repo_root) / INTEGRATION_V1_1_REL).resolve()
    policy = v11_dir / "integration_v1_1.py"
    if not policy.is_file() or not (v10_dir / "integration_core.py").is_file():
        raise GroundedUnavailable(f"Grounded runtime not found under {repo_root}")
    if _sha256(policy) != POLICY_V1_1_SHA256:
        raise GroundedUnavailable("integration_v1_1.py differs from its pin")
    for folder in (v10_dir, v11_dir):
        if str(folder) not in sys.path:
            sys.path.insert(0, str(folder))
    core = importlib.import_module("integration_core")
    runtime = importlib.import_module("integration_runtime")
    v11 = importlib.import_module("integration_v1_1")
    origins = {
        "integration_core": (core, v10_dir),
        "integration_runtime": (runtime, v10_dir),
        "integration_v1_1": (v11, v11_dir),
    }
    for name, (module, folder) in origins.items():
        if Path(str(module.__file__)).resolve().parent != folder:
            raise GroundedUnavailable(f"{name} was imported from {module.__file__}, not from {folder}")
    try:
        v11.check_frozen()  # the v1.0 files match the pins of policy v1.1
    except ValueError as exc:
        raise GroundedUnavailable(str(exc)) from exc
    return core, runtime, v11


POLICIES = ("corrected", "exact")


class GroundedEngine:
    """Runs S1 turns (policy v1.1) on a loaded demo backend. One grounded turn at a time.

    policy "exact": the frozen checks, as in the comparison. policy "corrected": the frozen checks with
    the three known false positives corrected (demo_checks.py); everything else is the frozen code.
    """

    def __init__(self, backend: StreamingBackend, cfg: DemoConfig, policy: str = "corrected"):
        if policy not in POLICIES:
            raise ValueError(f"Unknown policy {policy!r}; expected one of {POLICIES}")
        core, runtime, v11 = load_frozen_modules(cfg.repo_root)
        spec = core.SPEC
        for key, ours in (
            ("model_id", cfg.model_id),
            ("model_revision", cfg.model_revision),
            ("max_input_tokens", cfg.max_input_tokens),
        ):
            if spec[key] != ours:
                raise GroundedUnavailable(f"Demo setting {key}={ours!r} differs from S1's {spec[key]!r}")

        class S1Context(runtime.Context):  # type: ignore[name-defined]
            def verify_adapter(self) -> None:
                """S1 uses no adapter (the S3 adapter check is not needed and its files are on Sol only)."""

        try:
            self.ctx = S1Context(str(cfg.repo_root), str(cfg.hf_cache))
        except (ValueError, OSError, ImportError) as exc:
            raise GroundedUnavailable(f"Grounded context did not load: {exc}") from exc
        self.core = core
        self.runtime = runtime
        self.v11 = v11
        self.policy = policy
        self._handle = corrected_handle(v11, DemoChecks(core, v11)) if policy == "corrected" else v11.handle
        self.backend = backend
        self.max_new_tokens = int(spec["max_new_tokens"])
        self.works = tuple(sorted({str(d["work"]) for d in self.ctx.index["documents"]}))
        self.declines = decline_messages(self.works, v11.INQUIRY_FALLBACK)
        self.info = {
            "policy": v11.VERSION,
            "checks": "frozen" if policy == "exact" else "frozen, three false positives corrected (demo_checks.py)",
            "policy_sha256": POLICY_V1_1_SHA256,
            "frozen_sha256": dict(v11.FROZEN_SHA256),
            "system_prompt_sha256": core.digest(self.ctx.system),
            "passages": len(self.ctx.by_id),
            "works": list(self.works),
        }
        self._lock = threading.Lock()

    def route(self, history: list[dict], question: str) -> Route:
        """Plain reasoning or a source question, decided as S1 decides (plus two demo rules).

        S1's rule (frozen): a source question names Socrates, Plato, Xenophon, a dialogue, a quote or a
        source (`choose_mode`), or follows one (carry-over), or the retrieval finds an explicit work in
        it. Demo rules: a question naming a text the index does not hold gets an honest message
        (`NOT_INDEXED`), and a question naming a speaker of the dialogues (Nicias, Callicles, ...) is a
        source question, as is its follow-up.
        """
        names = tuple(dict.fromkeys(_NOT_INDEXED.findall(question)))
        if names:
            named_indexed = any(re.search(rf"\b{re.escape(w)}\b", question) for w in self.works)
            if not named_indexed or any(n in NOT_INDEXED_AUTHORS for n in names):
                return Route("not_indexed", "names a text not indexed", names)
        if self.runtime.choose_mode(question, history) == "source":
            return Route("source", "S1 rule")
        if self.ctx.retrieve(question, history)["interpretation"].get("explicit_source_ids"):
            return Route("source", "S1 rule (explicit work)")
        previous = history[-2]["content"] if len(history) >= 2 else ""
        if _SPEAKER.search(question) or _SPEAKER.search(previous):
            return Route("source", "names a speaker of the dialogues")
        return Route("inquiry", "S1 rule")

    def turn(
        self, history: list[dict], question: str, cancel: threading.Event | None = None, mode: str = "auto"
    ) -> GroundedTurn:
        """One S1 turn; raises GroundedCancelled when stopped. `history` is not modified.

        mode "auto" is S1's own routing; "source" runs the turn as a source question.
        """
        adapter = FrozenProtocolBackend(self.backend, self.core, self.max_new_tokens, cancel)
        with self._lock:
            t0 = time.monotonic()
            record, new_history = self._handle(self.ctx, adapter, list(history), question, mode)
            elapsed = round(time.monotonic() - t0, 3)
        return present(record, new_history, self.core, self.declines, elapsed, self.ctx.by_id)
