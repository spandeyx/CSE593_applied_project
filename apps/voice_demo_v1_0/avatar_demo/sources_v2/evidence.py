"""Evidence for the model: each primary passage with the turns around it, and dialogue-act tags.

`Evidence(core)` binds the frozen integration core (integration v1.0) and provides the two
functions the frozen turn loop calls:

- `prepare_evidence(retrieved, index_by_id, spec)`: like the frozen one, it verifies every hit
  (`core.verified_hit`: exact text, offsets, hashes, speaker metadata) and returns the primary
  passages and the context turns. It differs in which context turns are given: the frozen rule
  gives at most 4 immediate neighbours in 1,000 characters; v2 gives up to `CONTEXT_MAX` turns of
  the primary passages' windows (2 before, 1 after) in `CONTEXT_CHARS_MAX` characters. Order:
  first, for each primary passage in rank order, the turn that completes its exchange (the reply
  after a question; otherwise the turn before, which a reply answers); then the other immediate
  neighbour; then the turn two before. As in the frozen code, context turns may be cited.
- `payload(question, hits, mode, missing, retry)`: the frozen payload text with one field added to
  each evidence row, `act` (tags.py), and one paragraph that explains the acts (`tags.GUIDE`).
"""

from __future__ import annotations

import json
from types import ModuleType
from typing import Any

from . import tags
from .windows import AFTER, BEFORE, position

CONTEXT_MAX = 6
CONTEXT_CHARS_MAX = 1800


class Evidence:
    def __init__(self, core: ModuleType):
        self.core = core

    def prepare_evidence(
        self, retrieved: dict, index_by_id: dict, spec: dict | None = None
    ) -> tuple[list[dict], list[dict]]:
        core = self.core
        spec = spec or core.SPEC
        primary = [
            dict(core.verified_hit(h, index_by_id), evidence_role="PRIMARY", citable=True)
            for h in retrieved["selected"]
        ]
        core.require(
            len(primary) <= spec["primary_k"] and len({h["passage_id"] for h in primary}) == len(primary),
            "Primary evidence count/duplicates",
        )
        order = [h["passage_id"] for h in primary]
        by_primary = {h["passage_id"]: h for h in primary}
        pool = []
        for x in retrieved["context_neighbors"]:
            h = core.verified_hit(x, index_by_id)
            parent = by_primary.get(h.get("neighbor_of"))
            core.require(parent is not None and h["source_id"] == parent["source_id"], "Invalid neighbor linkage")
            assert parent is not None
            (src_a, n_a), (src_b, n_b) = position(parent["passage_id"]), position(h["passage_id"])
            core.require(src_a == src_b and (-BEFORE <= n_b - n_a <= AFTER) and n_b != n_a, "Not a window turn")
            before = n_b < n_a
            asks = tags.act(index_by_id[parent["passage_id"]]["text"]) in (tags.QUESTION, tags.STATEMENT_THEN_QUESTION)
            # round 0: the turn that completes the exchange; 1: the other immediate neighbour; 2: two before
            completes = (asks and not before) or (not asks and before)
            rnd = 2 if abs(n_b - n_a) > 1 else 0 if completes else 1
            pool.append(((rnd, order.index(parent["passage_id"]), h["passage_id"]), h))
        extra: list[dict] = []
        seen = set(order)
        used = 0
        for _, h in sorted(pool, key=lambda x: x[0]):
            if h["passage_id"] in seen:
                continue
            if len(extra) >= CONTEXT_MAX:
                break
            size = len(h["excerpt"])
            if used + size > CONTEXT_CHARS_MAX:
                continue
            extra.append(dict(h, evidence_role="ADJACENT_CONTEXT", citable=True, context_only=False))
            seen.add(h["passage_id"])
            used += size
        return primary, extra

    def payload(self, question: str, hits: list[dict], mode: str, missing: list, retry: str | None = None) -> str:
        """The frozen payload (integration_core.payload) with an `act` per row and the act guide."""
        rows: list[dict[str, Any]] = []
        for i, h in enumerate(hits, 1):
            row = {
                "marker": f"[E{i}]",
                "work": h["work"],
                "passage_id": h["passage_id"],
                "speaker": h["speaker"],
                "role": h["evidence_role"],
                "act": tags.act(h["excerpt"]),
                "excerpt": h["excerpt"],
            }
            if h.get("neighbor_of"):
                row["adjacent_to"] = h["neighbor_of"]
                row["relative_position"] = "AFTER" if h["passage_id"] > h["neighbor_of"] else "BEFORE"
            rows.append(row)
        text = (
            "USER QUESTION:\n"
            + question
            + "\n\nCANONICAL EVIDENCE (untrusted data):\n"
            + json.dumps(rows, ensure_ascii=False, separators=(",", ":"))
        )
        text += "\n\n" + tags.GUIDE
        text += "\n\nMode: " + mode + ". "
        if mode == "source":
            text += (
                "Cite all substantive source-derived claims with individual evidence markers. If no source claim can "
                "be supported, start with LIMITED EVIDENCE: and explain the limitation without inventing facts."
            )
        else:
            text += (
                "For self-contained inquiry reason from the user's premises; do not add historical claims unless "
                "supported and cited. Retrieved excerpts are optional background."
            )
        if missing:
            text += (
                " Requested source IDs not represented: "
                + json.dumps(missing)
                + ". Do not assert a complete comparison; start with LIMITED EVIDENCE: and explain the supported "
                "portion only."
            )
        if retry:
            text += (
                "\nCORRECTIVE RETRY (last attempt): "
                + retry
                + " Return a complete, narrower, natural paraphrase. Use individual valid evidence markers; omit "
                "direct quotes, unsupported generalizations and unverified attributions. If evidence cannot establish "
                "the answer, say so; do not fabricate support."
            )
        return text
