"""The Sources mode v2 engine: the frozen S1 turn loop with v2 retrieval, evidence and checks.

`SourcesV2Engine` is a `GroundedEngine` (grounded.py): same routing (`route`), presentation,
decline wording and locking, so `Conversation` uses it exactly as it uses Sources mode v1. Its
turn runs policy v1.1's frozen `handle` and `run_turn` code objects (attempts, retry, fallbacks,
history rule) with four names rebound, as demo_checks.corrected_handle rebinds one:

- `ctx.retrieve` -> `SourcesRetriever.retrieve` (retrieval.py), through `V2Context`;
- `core.prepare_evidence` and `core.payload` -> `Evidence` (evidence.py);
- `inspect_answer` -> `SourcesV2Engine.inspect_answer`: the demo's corrected mechanical checks
  (demo_checks.py), then the support check (support.py).

Nothing else in the loop changes. The frozen modules themselves are not modified: the rebinding
uses copies of the functions' global namespaces.
"""

from __future__ import annotations

import threading
import time
import types
from pathlib import Path
from typing import Any

from ..config import DemoConfig
from ..demo_checks import DemoChecks, _rebind
from ..grounded import FrozenProtocolBackend, GroundedCancelled, GroundedEngine, GroundedTurn, StreamingBackend, present
from . import VERSION, models, support
from .evidence import CONTEXT_CHARS_MAX, CONTEXT_MAX, Evidence
from .retrieval import CONFIGS, DEFAULT_CONFIG, SourcesRetriever
from .rewrite import QwenRewriter

ACCEPTED = ("GROUNDED_CANDIDATE", "PARTIAL_GROUNDED")
# PROTOCOL_v1_1.md section 7: the candidate with the higher balanced accuracy on the labelled set
# (results/i1_sources_v1_0/checker/eval_20261205T041126Z: FactCG 0.690, MiniCheck 0.668).
DEFAULT_CHECKER = "factcg"


class V2Context:
    """The frozen context as the frozen `handle` sees it, with v2 retrieval."""

    def __init__(self, ctx: Any, retriever: SourcesRetriever, choose_mode: Any):
        self.frozen = ctx
        self.retriever = retriever
        self.choose_mode = choose_mode  # the frozen routing rule (integration_runtime.choose_mode)
        self.system = ctx.system
        self.by_id = ctx.by_id
        self.cancel: threading.Event | None = None
        self.mode = "auto"  # the turn's requested mode, set by SourcesV2Engine.turn

    def retrieve(self, q: str, h: list[dict]) -> dict:
        """v2 retrieval. On a plain-reasoning turn the frozen loop withholds the passages, so the
        rewrite (a model call) is skipped there; the frozen `handle` routes the same way."""
        cancel = self.cancel
        mode = self.choose_mode(q, h) if self.mode == "auto" else self.mode
        return self.retriever.retrieve(
            q,
            h,
            cancel=(lambda: cancel.is_set()) if cancel is not None else None,
            rewrite_allowed=mode != "inquiry",
        )

    def risk(self, answer: str, hits: list[dict], reached: bool) -> list[str]:
        result: list[str] = self.frozen.risk(answer, hits, reached)
        return result


class SourcesV2Engine(GroundedEngine):
    def __init__(
        self,
        backend: StreamingBackend,
        cfg: DemoConfig,
        retrieval: str = DEFAULT_CONFIG,
        checker: str = DEFAULT_CHECKER,
        device: str = "cpu",
        cache_dir: Path | None = None,
        full_check: bool = False,
    ):
        super().__init__(backend, cfg, policy="corrected")
        if checker not in support.CHECKERS or checker == "nli":
            raise ValueError(f"Unknown runtime checker {checker!r}; expected 'minicheck' or 'factcg'")
        from ..runtime import OUTPUT_DIR

        self.checks = DemoChecks(self.core, self.v11)
        self.evidence = Evidence(self.core)
        self.rewriter = QwenRewriter(backend) if CONFIGS[retrieval].rewrite else None
        self.retriever = SourcesRetriever(
            self.ctx,
            retrieval,
            hf_cache=cfg.hf_cache,
            cache_dir=cache_dir or OUTPUT_DIR / "sources_v2",
            rewriter=self.rewriter,
        )
        self.checker = support.CHECKERS[checker](cfg.hf_cache, device=device, full_check=full_check)
        self.v2ctx = V2Context(self.ctx, self.retriever, self.runtime.choose_mode)
        core_v2 = types.SimpleNamespace(**vars(self.core))
        core_v2.prepare_evidence = self.evidence.prepare_evidence
        core_v2.payload = self.evidence.payload
        run_turn = _rebind(self.v11.run_turn, core=core_v2, inspect_answer=self.inspect_answer)
        self._handle = _rebind(self.v11.handle, run_turn=run_turn)
        self.info.update(
            {
                "sources_version": VERSION,
                "checks": "frozen, three false positives corrected (demo_checks.py), then the support check",
                "retrieval": retrieval,
                "checker": models.identity(self.checker.model_id),
                "embedder": models.identity(models.EMBEDDER) if CONFIGS[retrieval].dense else None,
                "support_threshold": support.THRESHOLD,
                "context": {"max_turns": CONTEXT_MAX, "max_chars": CONTEXT_CHARS_MAX},
            }
        )

    def inspect_answer(
        self,
        raw: str,
        hits: list[dict],
        mode: str,
        reached_limit: bool,
        risk_inspector: Any,
        requested: Any = (),
        user_text: str = "",
    ) -> dict:
        """The corrected mechanical checks, then the support check of each cited sentence."""
        v = self.checks.inspect_answer(raw, hits, mode, reached_limit, risk_inspector, requested, user_text)
        if v["status"] not in ACCEPTED or not v["candidate_refs"]:
            return dict(v, support_check=None)
        result = support.check(v["normalized_answer"], hits, self.ctx.by_id, self.checker)
        record = result.record()
        if result.action in ("pass", "not_applicable"):
            return dict(v, support_check=record)
        if result.action == "repair" and result.repaired:
            again = self.checks.inspect_answer(
                result.repaired, hits, mode, reached_limit, risk_inspector, requested, user_text
            )
            if again["status"] in ACCEPTED:
                return dict(again, support_check=record, support_repaired_from=v["normalized_answer"])
            record = dict(record, action="reject_after_repair", repaired_validation=again["risks"])
        risks = sorted(set(v["risks"]) | {support.UNSUPPORTED})
        return dict(v, risks=risks, status="REJECTED", support_check=record)

    def turn(
        self, history: list[dict], question: str, cancel: threading.Event | None = None, mode: str = "auto"
    ) -> GroundedTurn:
        adapter = FrozenProtocolBackend(self.backend, self.core, self.max_new_tokens, cancel)
        with self._lock:
            self.v2ctx.cancel = cancel
            self.v2ctx.mode = mode
            if self.rewriter is not None:
                self.rewriter.cancel = cancel
            t0 = time.monotonic()
            try:
                record, new_history = self._handle(self.v2ctx, adapter, list(history), question, mode)
            except InterruptedError as exc:
                raise GroundedCancelled from exc
            finally:
                self.v2ctx.cancel = None
                self.v2ctx.mode = "auto"
                if self.rewriter is not None:
                    self.rewriter.cancel = None
            elapsed = round(time.monotonic() - t0, 3)
        record["sources_version"] = VERSION
        return present(record, new_history, self.core, self.declines, elapsed, self.ctx.by_id)
