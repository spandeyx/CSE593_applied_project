"""Paired tests for the I-1 instruments (PROTOCOL_v1_0.md section 6, PROTOCOL_v1_1.md section 7).

The bootstrap interval and Holm's adjustment are the I-3 suite's own, tested functions (imported
from its `runtime/stats.py` by path, so the two packages need not share a name). Added here:

- `randomisation_test`: the paired sign-flip (randomisation) test for 40 questions. Pairs with a
  zero difference do not change the statistic and are left out. With at most `MAX_EXACT` non-zero
  differences every sign pattern is enumerated (exact); otherwise `DRAWS` random patterns are drawn
  with a fixed seed, and the observed pattern is counted, so the p-value is never 0
  (Phipson and Smyth, 2010). For differences of 0/1 outcomes the exact version is the exact
  two-sided McNemar (sign) test.
- `wilson`: the Wilson score interval for a proportion.
- `balanced_accuracy` and the confusion counts for the checker evaluation.
- `cohen_kappa`: Cohen's kappa for two labellers (Cohen, 1960), with the raw agreement and the
  agreement table.
"""

from __future__ import annotations

import importlib.util
import math
import random
from collections.abc import Sequence
from itertools import product
from types import ModuleType
from typing import Any

from .gold import REPO_ROOT

MAX_EXACT = 20
DRAWS = 100_000
SEED = 20261204
TOLERANCE = 1e-12
SUITE_STATS = REPO_ROOT / "experiments/scenario_suite/v1_0/scenario_suite_v1_0/runtime/stats.py"


def _suite_stats() -> ModuleType:
    spec = importlib.util.spec_from_file_location("scenario_suite_v1_0_stats", SUITE_STATS)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load {SUITE_STATS}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


suite_stats = _suite_stats()
bootstrap_ci = suite_stats.bootstrap_ci
holm = suite_stats.holm


def randomisation_test(diffs: Sequence[float], draws: int = DRAWS, seed: int = SEED) -> dict[str, Any]:
    """Two-sided p-value of the paired sign-flip test on the mean difference."""
    nonzero = [d for d in diffs if abs(d) > TOLERANCE]
    m = len(nonzero)
    if m == 0:
        return {"p": 1.0, "method": "no non-zero differences", "nonzero": 0}
    observed = abs(sum(nonzero))
    size = abs(nonzero[0])
    if all(abs(abs(d) - size) <= TOLERANCE for d in nonzero):  # equal sizes (0/1 outcomes): the binomial count
        k = round(observed / size)  # |wins - losses|
        tail = sum(math.comb(m, w) for w in range(m + 1) if abs(2 * w - m) >= k)
        return {"p": tail / (1 << m), "method": "exact (equal-size differences, binomial)", "nonzero": m}
    if m <= MAX_EXACT:
        hits = sum(
            abs(sum(s * d for s, d in zip(signs, nonzero, strict=True))) >= observed - TOLERANCE
            for signs in product((1, -1), repeat=m)
        )
        return {"p": hits / (1 << m), "method": "exact", "nonzero": m}
    rng = random.Random(seed)
    hits = 1  # the observed pattern
    for _ in range(draws):
        if abs(sum(d if rng.random() < 0.5 else -d for d in nonzero)) >= observed - TOLERANCE:
            hits += 1
    return {"p": hits / (draws + 1), "method": f"Monte Carlo, {draws} draws, seed {seed}", "nonzero": m}


def paired(before: Sequence[float], after: Sequence[float]) -> dict[str, Any]:
    """Mean difference (after - before), bootstrap interval, wins/ties/losses and the randomisation test."""
    if len(before) != len(after) or not before:
        raise ValueError("Paired measures need the same, non-zero length")
    diffs = [a - b for a, b in zip(after, before, strict=True)]
    ci = bootstrap_ci(diffs)
    return {
        "n": len(diffs),
        "before_mean": sum(before) / len(before),
        "after_mean": sum(after) / len(after),
        "mean_difference": sum(diffs) / len(diffs),
        "bootstrap_95": list(ci) if ci is not None else None,
        "wins": sum(d > TOLERANCE for d in diffs),
        "ties": sum(abs(d) <= TOLERANCE for d in diffs),
        "losses": sum(d < -TOLERANCE for d in diffs),
        "test": randomisation_test(diffs),
    }


def wilson(successes: int, n: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    """Wilson score 95% interval for successes / n (None for n = 0)."""
    if n == 0:
        return None
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def balanced_accuracy(gold_supported: Sequence[bool], predicted_supported: Sequence[bool]) -> dict[str, Any]:
    """BAcc with 'unsupported' as the positive class for precision and recall; Wilson intervals."""
    pairs = list(zip(gold_supported, predicted_supported, strict=True))
    tp = sum(not g and not p for g, p in pairs)  # unsupported, flagged
    fn = sum(not g and p for g, p in pairs)  # unsupported, passed
    tn = sum(g and p for g, p in pairs)  # supported, passed
    fp = sum(g and not p for g, p in pairs)  # supported, flagged
    recall_unsup = tp / (tp + fn) if tp + fn else None
    recall_sup = tn / (tn + fp) if tn + fp else None
    bacc = (recall_unsup + recall_sup) / 2 if recall_unsup is not None and recall_sup is not None else None
    return {
        "n": len(pairs),
        "confusion": {
            "unsupported_flagged": tp,
            "unsupported_passed": fn,
            "supported_passed": tn,
            "supported_flagged": fp,
        },
        "balanced_accuracy": bacc,
        "unsupported_recall": recall_unsup,
        "unsupported_recall_wilson": wilson(tp, tp + fn),
        "unsupported_precision": tp / (tp + fp) if tp + fp else None,
        "unsupported_precision_wilson": wilson(tp, tp + fp),
        "supported_recall": recall_sup,
        "supported_recall_wilson": wilson(tn, tn + fp),
    }


def cohen_kappa(a: Sequence[str], b: Sequence[str], categories: Sequence[str]) -> dict[str, Any]:
    """Cohen's kappa of two labellers over the same items; None if the chance agreement is 1."""
    pairs = list(zip(a, b, strict=True))
    unknown = {x for pair in pairs for x in pair} - set(categories)
    if unknown:
        raise ValueError(f"Labels not among the categories: {sorted(unknown)}")
    n = len(pairs)
    table = {r: {c: sum(x == r and y == c for x, y in pairs) for c in categories} for r in categories}
    if n == 0:
        return {"n": 0, "kappa": None, "observed": None, "expected": None, "table": table}
    observed = sum(x == y for x, y in pairs) / n
    expected = sum((sum(table[c].values()) / n) * (sum(table[r][c] for r in categories) / n) for c in categories)
    kappa = None if math.isclose(expected, 1.0) else (observed - expected) / (1 - expected)
    return {"n": n, "kappa": kappa, "observed": observed, "expected": expected, "table": table}
