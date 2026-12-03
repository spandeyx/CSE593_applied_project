"""S1/S3 grounded policy v1.1: two bounded corrections to the frozen integration v1.0 package.

The frozen package (`integration_core.py`, `integration_runtime.py`) is imported unchanged and
pinned by SHA-256. v1.1 changes only:

1. Quote rule. v1.0 required every quotation-marked span to appear word for word in a cited
   excerpt, so it also rejected the user's own words ("what do you mean by "effective"?") and
   invented examples (she might say: "..."). v1.1 accepts a quoted span that is
     (a) word for word in a cited excerpt (as v1.0), or
     (b) the user's own words from this conversation, or
     (c) in an answer that makes no reference to any source at all: no evidence marker, no
         source language (Plato, Socrates, works ...), no named dialogue speaker and no phrase
         such as "the passage" or "the provided evidence", judged outside the quotation marks.
   (b) applies outside source mode only: in a source answer the user's words could be presented
   as a source's. Any other quote stays rejected. The whole answer is judged, not one sentence: a sentence-level
   rule accepted a quote invented for Socrates ("He asks, "Would you agree?"") whose citation
   marker stood in the next sentence (integration live run, commitment_revision).
2. Evidence for plain reasoning. In inquiry mode (no source request in this or the previous user
   turn, no explicit source), v1.0 still placed retrieved Plato excerpts in the prompt; on the
   development set every fifth S1 draft then brought in Plato unasked. v1.1 sends no excerpts in
   inquiry mode (recorded as `evidence_policy`); source mode is unchanged. The fallback message
   for such a turn no longer speaks of source evidence.

Everything else (routing, retrieval, prompt, policy text, other checks, retry, history, speech)
is the frozen v1.0 code. The integration review of 2026-11-30 recommended both corrections and
required that any change be applied to S1 and S3 alike and frozen before the final benchmark.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any

import integration_core as core
import integration_runtime as runtime

VERSION = "S1_S3_GROUNDED_POLICY_V1_1"
FROZEN_SHA256 = {
    "integration_core.py": "1c6e8c4a31f46eb9896c7cd1afeb5bbe1358dabcce0270a67c05259f765dd988",
    "integration_runtime.py": "dd8c5dd4aa8a1ec38483f02daedc1a77bb7a5a213982e57b6c31ba8575187840",
    "integration_spec.json": "ef7e5479fcfcfb15ef4cfa5e52da203284ed9115158ddf0dd3b3d0f75d5d928c",
}
QUOTE_RISK = "NONEXACT_OR_UNCITED_QUOTE"
SPEAKERS = (
    "Socrates|Crito|Nicias|Laches|Meno|Gorgias|Polus|Callicles|Euthyphro|Protagoras|Charmides|Critias|"
    "Lysis|Lysimachus|Melesias|Hippocrates|Menexenus|Anytus|Meletus|Chaerephon|Ion|Xenophon"
)
SOURCE_REFERENCE = re.compile(
    r"\b(?:" + SPEAKERS + r")\b"
    r"|\b(?:the|this|that|these|those|provided|retrieved|cited|supplied)\s+"
    r"(?:passages?|excerpts?|evidence|texts?|sources?|dialogues?)\b",
    re.I,
)
INQUIRY_FALLBACK = "I could not give an answer that passed my own checks. Could you narrow or rephrase the question?"


def check_frozen() -> None:
    """The imported v1.0 modules are the pinned files."""
    folder = Path(core.__file__).resolve().parent
    core.require(Path(runtime.__file__).resolve().parent == folder, "v1.0 modules from different folders")
    for name, expected in FROZEN_SHA256.items():
        actual = hashlib.sha256((folder / name).read_bytes()).hexdigest()
        core.require(actual == expected, f"Frozen integration file differs from its pin: {name}")


def _norm(text: str) -> str:
    text = text.casefold().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(text.split()).strip(" .,;:!?\"'")


def is_users_words(quoted: str, normalized_user_text: str) -> bool:
    """The quoted span occurs in the user's text as whole words (case and spacing ignored)."""
    q = _norm(quoted)
    return bool(q) and re.search(r"(?<!\w)" + re.escape(q) + r"(?!\w)", normalized_user_text) is not None


def refers_to_sources(answer: str) -> bool:
    """Whether the answer, outside quotation marks, refers to any source."""
    outside = core.QUOTES.sub(" ", answer)
    return bool(core.MARKER.search(outside) or core.SOURCE_LANGUAGE.search(outside) or SOURCE_REFERENCE.search(outside))


def quote_problems(answer: str, cited: list[dict], mode: str, user_text: str) -> list[str]:
    """Quoted spans that v1.1 still rejects (empty list: every quote is acceptable)."""
    strict = mode == "source" or refers_to_sources(answer)
    users = _norm(user_text)
    bad = []
    for q in core.QUOTES.finditer(answer):
        val = next(v for v in q.groups() if v is not None)
        if any(val in h["excerpt"] for h in cited):
            continue  # (a) exact quote of a cited excerpt
        if mode != "source" and is_users_words(val, users):
            continue  # (b) the user's own words (not in source mode: there they could be presented as a source's)
        if not strict:
            continue  # (c) no source is referred to anywhere in the answer
        bad.append(val)
    return bad


def inspect_answer(raw, hits, mode, reached_limit, risk_inspector, requested=(), user_text=""):
    """The frozen `inspect_answer`, with v1.0's quote finding re-judged by the v1.1 rule."""
    v = core.inspect_answer(raw, hits, mode, reached_limit, risk_inspector, requested)
    if QUOTE_RISK not in v["risks"]:
        return v
    answer = v["normalized_answer"]
    cited = [hits[i - 1] for i in v["candidate_refs"] if 1 <= i <= len(hits)]
    if quote_problems(answer, cited, mode, user_text):
        return v
    risks = [x for x in v["risks"] if x != QUOTE_RISK]
    # Same order of decisions as the frozen function: issues, limited evidence, citations.
    limited = answer.startswith("LIMITED EVIDENCE:") or bool(v["missing_cited_sources"])
    if risks:
        status = "REJECTED"
    elif limited:
        status = "PARTIAL_GROUNDED"
    elif v["candidate_refs"]:
        status = "GROUNDED_CANDIDATE"
    else:
        status = "INQUIRY_CANDIDATE"
    cleared = [next(x for x in q.groups() if x is not None) for q in core.QUOTES.finditer(answer)]
    return dict(v, risks=risks, status=status, quote_rule_v1_1_cleared=cleared)


def run_turn(
    backend, system, history, question, mode, retrieved, index_by_id, risk_inspector, spec=core.SPEC, withheld=False
):
    """The frozen `run_turn`, line for line, except where marked `v1.1`."""
    primary, extra = core.prepare_evidence(retrieved, index_by_id, spec)
    requested = retrieved["interpretation"].get("explicit_source_ids", [])
    missing = sorted(set(requested) - {h["source_id"] for h in primary})
    base = {
        "user": question,
        "mode": mode,
        "primary_evidence": primary,
        "adjacent_candidates": extra,
        "retrieval_diagnostics": retrieved["diagnostics"],
        "source_interpretation": retrieved["interpretation"],
        "retriever": retrieved["mode"],
    }
    user_text = "\n".join([m["content"] for m in history if m["role"] == "user"] + [question])  # v1.1
    attempts = []
    chosen = None
    hits = primary + extra

    def fallback(reason):
        if retrieved["interpretation"].get("needs_clarification"):
            text = "The source reference is ambiguous. Which dialogue or author do you mean?"
        elif primary:
            text = (
                "I could not establish a sufficiently supported answer from these excerpts. I can show the retrieved "
                "passages, but I should not present an unverified interpretation as established."
            )
        elif withheld:  # v1.1: no excerpts were sent for plain reasoning, so do not speak of source evidence
            text = INQUIRY_FALLBACK
        else:
            text = "I do not have sufficient verified source evidence for that question. Could you narrow the inquiry?"
        return dict(
            base,
            status="EVIDENCE_ONLY_FALLBACK",
            reason=reason,
            attempts=attempts,
            answer_text=text,
            speech_text=text,
            citations=[],
            retrieved_evidence_not_claim_certified=primary,
            provided_evidence=hits,
            history_dropped_pairs=0,
        )

    if retrieved["interpretation"].get("needs_clarification"):
        return fallback("AMBIGUOUS_SOURCE")
    if not primary and mode == "source":
        return fallback("NO_VERIFIED_EVIDENCE")
    reserve = "; ".join(
        [
            "UNAPPROVED_BRACKET_SYNTAX",
            "NONEXACT_OR_UNCITED_QUOTE",
            "UNSUPPORTED_UNIVERSAL_LANGUAGE_RISK",
            "INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE",
            "GENERATION_LIMIT_REACHED",
            "MISSING_COMPARISON_SOURCE",
        ]
    )
    while True:
        try:
            backend.prepare(system, [], core.payload(question, hits, mode, missing, reserve))
            break
        except core.InputBudgetError:
            if len(hits) > len(primary):
                hits = hits[:-1]
            else:
                return fallback("CURRENT_TURN_INPUT_BUDGET")
    for number in range(1, spec["max_attempts"] + 1):
        retry = None
        if number == 2:
            retry = "; ".join(attempts[-1]["validation"]["risks"] or ["MISSING_OR_LIMITED_EVIDENCE"])
        try:
            prepared = backend.prepare(system, history, core.payload(question, hits, mode, missing, retry))
        except core.InputBudgetError:
            break
        generated = backend.generate(prepared)
        validation = inspect_answer(
            generated["raw"], hits, mode, generated["generation_reached_limit"], risk_inspector, requested, user_text
        )  # v1.1: quote rule with the user's words
        if missing and validation["status"] == "GROUNDED_CANDIDATE":
            validation["status"] = "PARTIAL_GROUNDED"
        attempt = dict(
            generated,
            attempt=number,
            retry_reason=retry,
            validation=validation,
            input_tokens=prepared["input_tokens"],
            prompt_sha256=prepared["prompt_sha256"],
            dropped_oldest_pairs=prepared["dropped_oldest_pairs"],
        )
        attempts.append(attempt)
        status = validation["status"]
        if status in ("GROUNDED_CANDIDATE", "INQUIRY_CANDIDATE"):
            chosen = attempt
            break
        if status == "PARTIAL_GROUNDED" and chosen is None:
            chosen = attempt
            if missing:
                break
    if chosen is None:
        return fallback("NO_ACCEPTABLE_ATTEMPT")
    val = chosen["validation"]
    answer = val["normalized_answer"]
    status = val["status"]
    if status == "PARTIAL_GROUNDED" and not answer.startswith("LIMITED EVIDENCE:"):
        answer = "LIMITED EVIDENCE: " + answer
    return dict(
        base,
        status=status,
        reason="MECHANICAL_CHECKS_ONLY_SEMANTIC_REVIEW_REQUIRED",
        attempts=attempts,
        chosen_attempt=chosen["attempt"],
        answer_text=answer,
        speech_text=core.speech(answer),
        citations=core.exposed_sources(hits, val["candidate_refs"]),
        provided_evidence=hits,
        retrieved_evidence_not_claim_certified=[],
        history_dropped_pairs=chosen["dropped_oldest_pairs"],
    )


def handle(ctx: Any, backend: Any, history: list, q: str, mode: str) -> tuple[dict, list]:
    """The frozen `handle`; v1.1 sends no excerpts when the turn is plain reasoning (inquiry mode)."""
    if mode == "auto":
        mode = runtime.choose_mode(q, history)
    r = ctx.retrieve(q, history)
    if r["interpretation"].get("explicit_source_ids"):
        mode = "source"
    withheld = mode == "inquiry"  # v1.1
    if withheld:
        retrieved_ids = [h["passage_id"] for h in r["selected"]]
        r = dict(r, selected=[], context_neighbors=[])
    turn = run_turn(backend, ctx.system, history, q, mode, r, ctx.by_id, ctx.risk, withheld=withheld)
    turn["evidence_policy"] = (
        {"version": VERSION, "excerpts_sent": False, "retrieved_not_sent": retrieved_ids}
        if withheld
        else {"version": VERSION, "excerpts_sent": True}
    )
    return turn, core.extend_history(history, turn)
