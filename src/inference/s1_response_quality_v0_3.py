#!/usr/bin/env python3
"""Conservative, generic S1 response-risk screen; NOT a semantic entailment judge.

Only flags detectable response defects: exhausted token budget, unfinished tail,
strong unattributed universal statements, interrogative-source -> declarative
speaker stance, and excessive answer length. No source text, quotations, or
model output is modified. All 'PASS' results still require claim-level review.
"""
from __future__ import annotations
import re

VERSION = "S1_RESPONSE_QUALITY_RISK_SCREEN_V0_3"
MAX_WORDS = 160
# Generic, domain-independent surface indicators of unjustifiably categorical
# *assertions*. False positives lead to bounded paraphrase or safe refusal,
# never silently to an unsupported citation.
ABSOLUTE = re.compile(
    r"\b(?:no\s+(?:human(?:\s+being)?|person|one|man|woman)|"
    r"all\s+(?:humans?|people|men|women)|every(?:one|body)|"
    r"nobody|none|never|always|the\s+only\s+true)\b", re.I)
ASSERTION = re.compile(
    r"\b(?:says?|states?|asserts?|claims?|maintains?|"
    r"affirms?|declares?|endorses?|believes?|concludes?|holds?|argues?)\b", re.I)
QUESTION_FRAME = re.compile(
    r"\b(?:asks?|questions?|wonders?|inquires?|poses?|"
    r"whether|if\s+(?:it|that|this)\s+is\s+so|"
    r"does\s+not\s+(?:assert|establish|conclude|endorse))\b", re.I)
CITATION = re.compile(r"\[E(\d+)\]")


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.casefold()).strip()


def inspect(answer: str, passages: list[dict], reached_limit: bool) -> list[str]:
    """Return sorted risk codes. Empty => eligible for independent human review.

    Never infer philosophical entailment or speaker identity beyond metadata.
    """
    issues: set[str] = set()
    if not isinstance(answer, str) or not answer.strip():
        return ["EMPTY_ANSWER"]
    if reached_limit:
        issues.add("GENERATION_LIMIT_REACHED")
    # Detect syntactic incompleteness after trailing citation marks. Do not try
    # to repair final punctuation: the output is evidence, not an editable draft.
    tail = re.sub(r"(?:\s*\[E\d+\]\s*)+$", "", answer.strip())
    tail = re.sub(r"[*_\s]+$", "", tail)
    if not tail.endswith((".", "?", "!", '”', '"', "’")):
        issues.add("UNFINISHED_ANSWER_TAIL")
    if len(re.findall(r"\b[\w'-]+\b", answer)) > MAX_WORDS:
        issues.add("EXCESSIVE_RESPONSE_LENGTH")

    for m in CITATION.finditer(answer):
        num = int(m.group(1))
        if not (1 <= num <= len(passages)):
            continue  # original strict validator handles marker range
        hit = passages[num-1]
        prefix = answer[:m.start()]
        para = re.split(r"\n\s*\n", prefix)[-1]
        # Only query-to-assertion risk, never 'speaker is verified' equivalence.
        metadata = hit.get("speaker") or {}
        speaker = metadata.get("label")
        source = (hit.get("excerpt") or "").strip()
        if (metadata.get("status") == "EXPLICIT_PASSAGE_LABEL" and
                isinstance(speaker,str) and speaker and source.endswith("?") and
                re.search(r"\b"+re.escape(speaker)+r"\b", para, re.I) and
                ASSERTION.search(para) and not QUESTION_FRAME.search(para)):
            issues.add("INTERROGATIVE_SOURCE_AS_ENDORSED_STANCE")

    # Generic absolute-claim risk; match against the *supplied* evidence only.
    # This is a conservative prompt-repair trigger, not a truth/falsity decision.
    evidence = _normalize("\n".join(h.get("excerpt","") for h in passages))
    for paragraph in re.split(r"\n\s*\n", answer):
        for clause in re.split(r"(?<=[.!?])\s+", paragraph):
            if clause.lstrip().startswith(("?",)):
                continue
            if "?" in clause and not ("." in clause or "!" in clause):
                continue
            for match in ABSOLUTE.finditer(clause):
                phrase = _normalize(match.group())
                if phrase not in evidence and not re.search(
                    r"\b(?:does\s+not\s+(?:show|establish|prove|mean)|"
                    r"cannot\s+infer|not\s+(?:necessarily|supported|established))\b",
                    clause, re.I):
                    issues.add("UNSUPPORTED_UNIVERSAL_LANGUAGE_RISK")
    return sorted(issues)


def revision_payload(original_payload: str, risks: list[str], prior_quote_repair: bool) -> str:
    if not original_payload or not isinstance(original_payload,str):
        raise ValueError("Exact original evidence payload required")
    # The existing v0.2 retry directive stays unchanged when its behavior is
    # required; never weaken or replace quotation rules in a later attempt.
    import s1_quote_retry_v0_2 as quote_retry
    prefix = (quote_retry.repair_payload(original_payload) if prior_quote_repair
              else original_payload)
    directive = (
        "FINAL BOUNDED REVISION — do not repeat the previous draft. "
        "This response must be finished within the unchanged output-token limit.\n"
        "Use 60–110 words, at most two short paragraphs, one complete Socratic "
        "question if helpful, and [E#] citations for each source-derived claim. "
        "Do not use direct quotations or new sources. Do not invent Stephanus.\n"
        "Report only what the displayed excerpts demonstrate. A speaker's "
        "interrogative utterance is a question being tested, NOT evidence of "
        "their settled position; use 'asks whether' rather than 'states that'. "
        "Do not assert that all/no/every people have a property unless the "
        "supplied evidence explicitly proves that scope. Signpost any broader "
        "connection as a tentative interpretation. When evidence or speaker "
        "identity is incomplete, qualify it. Finish with a complete sentence.\n"
        "Risk flags to address: " + ", ".join(risks) + "."
    )
    return prefix + "\n\n" + directive
