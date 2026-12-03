#!/usr/bin/env python3
"""General, evidence-indexed speech-act prompt for ONE bounded S1 quality retry.

Only changes the FINAL quality retry user payload. Passages are read, not edited.
Does not certify philosophical entailment, verify speaker identity, or alter the
frozen quotation validator, original generation, retriever, or quality screen.
"""
from __future__ import annotations

import re

import s1_quality_retry_v0_3_1 as previous_retry

VERSION = "S1_EVIDENCE_INDEXED_QUALITY_RETRY_V0_3_2"
MAX_SPEECH_ACT_LINES = 4


def _speech_act_constraints(passages: list[dict]) -> str:
    """Derive per-citation instructions ONLY from displayed passage evidence.

    Punctuation is a conservative speech-act cue; metadata is never silently
    upgraded from UNVERIFIED_OR_MULTIPLE to a named dramatic speaker.
    """
    lines: list[str] = []
    for i, passage in enumerate(passages, 1):
        source = passage.get("excerpt") or ""
        if not isinstance(source, str):
            continue
        # Some canonical excerpts contain an editorial parenthetical after the
        # actual question. Remove only a short terminal parenthetical for the
        # speech-act cue, NEVER from the displayed or citable source text.
        speech_text = re.sub(r"\s*\([^()]{0,120}\)\s*$", "", source.rstrip()).rstrip()
        if not speech_text.endswith("?"):
            continue
        source_metadata = passage.get("speaker") or {}
        if not isinstance(source_metadata, dict):
            source_metadata = {}
        work = str(passage.get("work") or "the cited work")[:100]
        marker = f"[E{i}]"
        if source_metadata.get("status") == "EXPLICIT_PASSAGE_LABEL" and source_metadata.get("label"):
            label = str(source_metadata["label"])[:100]
            who = f"The recorded speaker {label}"
            subject = f"{label} asks whether"
        else:
            who = "The dramatic speaker is unverified or mixed"
            subject = "The passage asks whether"
        lines.append(
            f"{marker}, work={work}: {who}; this entire cited excerpt ends in a QUESTION MARK. "
            f"For any argument based on {marker}, use the question-faithful wording "
            f"{subject} [careful paraphrase of the question] {marker}. "
            f"Do NOT report the proposition in {marker} as asserted, held, believed, "
            f"declared, concluded, or established by that speaker on this evidence alone."
        )
    if not lines:
        return "No excerpt ending in a question mark was identified; do not infer a speaker's stance from a question."
    return "\n".join(lines[:MAX_SPEECH_ACT_LINES])


def revision_payload(original_payload: str, risks: list[str],
                     prior_quote_repair: bool, passages: list[dict]) -> str:
    """Build a single versioned retry prompt; never modify canonical evidence."""
    if not isinstance(passages, list) or not 1 <= len(passages) <= 4 or not all(isinstance(p, dict) for p in passages):
        raise ValueError("Exact 1–4 selected evidence passage records required")
    base = previous_retry.revision_payload(original_payload, risks, prior_quote_repair)
    return base + "\n\n" + (
        "EVIDENCE-INDEXED SPEECH-ACT INSTRUCTIONS (final quality retry):\n"
        + _speech_act_constraints(passages) + "\n"
        "Answer in 45–85 words using short, complete sentences. For a cross-work "
        "comparison, distinguish each dialogue's evidence; cite an independently "
        "relevant excerpt from each work or explicitly say what is missing. "
        "Distinguish your own closing question from a historically recorded "
        "speaker's question: say One might ask, not Socrates asks, unless the "
        "cited source actually contains that question. No quotation marks. "
        "The above instructions concern speech-act interpretation only; "
        "they do not license uncited philosophical conclusions."
    )
