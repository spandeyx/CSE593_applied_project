#!/usr/bin/env python3
"""S1 quote-retry guard: exactly one retry for the frozen non-exact quote error.

No normalization, source selection changes, automatic stance repair, quote insertion,
or relaxation of the original citation validator is performed here.
"""

VERSION = "S1_NONEXACT_QUOTE_RETRY_ONCE_V0_2"
NONEXACT_QUOTE_REASON = (
    "Non-exact quotation generated; quote source text only through verified trace"
)
REPAIR_DIRECTIVE = """

SECOND ATTEMPT — THE PRIOR DRAFT WAS REJECTED FOR A NON-EXACT QUOTATION.
Produce a NEW answer based on exactly the same supplied E1–E4 evidence. Follow these
constraints rather than repeating or minimally reformatting the prior answer:
* DO NOT reproduce any text as a direct quotation. Do not use single/double,
  straight/curly quotation marks to present source words. PARAPHRASE IN YOUR OWN WORDS.
* Cite each substantive source-based statement with the appropriate existing [E#].
  Do not refer to evidence outside the supplied excerpts. Do not invent Stephanus
  references, different passage IDs, or citations.
* A dramatic speaker ASKING a question does not establish that speaker's endorsement.
  Describe a Socrates question as a question, not as his settled philosophical claim.
  Distinguish Socrates, Crito, Nicias, and other speakers when evidence identifies them;
  when the dramatic speaker is unverified, qualify the attribution.
* Where the excerpts do not substantiate a claim, say so and ask a focused Socratic
  follow-up. Keep the reply concise and grounded in its cited passages.
* No quotation repair, punctuation substitution, or citation invention is permitted.
""".strip("\n")


def should_retry(reason: str, accepted: bool) -> bool:
    return not accepted and reason == NONEXACT_QUOTE_REASON


def repair_payload(original_payload: str) -> str:
    if not isinstance(original_payload, str) or not original_payload:
        raise ValueError("Original evidence payload is required")
    return original_payload + "\n\n" + REPAIR_DIRECTIVE
