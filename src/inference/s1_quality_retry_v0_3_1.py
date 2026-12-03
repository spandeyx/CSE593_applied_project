#!/usr/bin/env python3
"""Single bounded final-attempt prompt refinement for the observed v0.3 failures.

Only influences the THIRD attempt when a mechanically valid answer was already
rejected by the frozen v0.3 quality screen. Does not modify text, retrieval,
weights, citation validation, risk thresholds, or accepted-answer decisions.
"""
from __future__ import annotations

import s1_response_quality_v0_3 as prior_quality

VERSION = "S1_QUALITY_RETRY_DIRECTIVE_V0_3_1"

FINAL_CONSTRAINTS = """
FINAL-ATTEMPT OUTPUT RULES — use the SAME four E-numbered excerpts.
Produce two or three SHORT, complete sentences (65–100 words total), optionally
followed by ONE short question. Every source-derived claim needs [E1]–[E4].
Use ONLY paraphrase. NEVER output quote marks anywhere: no straight or curly
single/double quotation marks, even for the user's own words or terminology.
An excerpt spoken as a question is evidence that the speaker ASKS or TESTS a
proposition, not that the speaker asserts or endorses its truth. Refer to the
speech act faithfully. Do not infer a speaker from unverified metadata.
Avoid categorical universalizations (everyone, all humans/men/people, nobody,
no person, only true) or indirect rhetorical universalizations. State a narrower
claim demonstrably supported by the cited excerpt instead.
If the supplied passages lack enough support for a requested comparison,
acknowledge that limitation and ask a focused question rather than inventing
what either author or dramatic speaker believed.
Complete the final sentence. Do not use headings, citations to uncited context,
new sources, or Stephanus references. Do not revise the source passage itself.
""".strip()


def revision_payload(original_payload: str, risks: list[str], prior_quote_repair: bool) -> str:
    if not isinstance(original_payload, str) or not original_payload:
        raise ValueError("Original exact evidence payload required")
    if not isinstance(risks, list) or not risks:
        raise ValueError("Only a detected v0.3 quality risk authorizes this retry")
    # Keep v0.3 and v0.2 inherited directives in place, without changing them.
    return (prior_quality.revision_payload(original_payload, risks, prior_quote_repair)
            + "\n\n" + FINAL_CONSTRAINTS)
