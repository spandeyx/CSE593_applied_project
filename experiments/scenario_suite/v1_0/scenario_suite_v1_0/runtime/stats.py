"""Paired statistics for before/after comparisons with the conversation as the unit (pure Python).

The unit of analysis is the scenario (one conversation): each scenario contributes one paired
difference (after minus before). Turns inside a conversation are never treated as independent.

- `sign_flip_test`: exact two-sided paired permutation test of the mean difference. Under the null
  hypothesis each difference is equally likely to have either sign; all 2^n sign patterns are
  enumerated, and p is the share whose |sum| is at least the observed |sum| (Fisher-Pitman paired test).
- `sign_test`: exact two-sided binomial test on wins and losses (ties dropped).
- `bootstrap_ci`: percentile interval of the mean difference from resampling whole scenarios.
- `d_z`: mean difference divided by the standard deviation of the differences.
- `holm`: Holm's step-down adjustment for a family of secondary tests.
- `cohen_kappa`: chance-corrected agreement of two binary raters (proxy check against reviewer).
"""

from __future__ import annotations

import math
import random
import statistics
from collections.abc import Mapping, Sequence
from itertools import product
from typing import Any

TOLERANCE = 1e-9  # differences of shares are compared with this tolerance (floating point)
BOOTSTRAP_RESAMPLES = 10_000
BOOTSTRAP_SEED = 20261203
MAX_EXACT_N = 20  # 2^20 sign patterns; the suite has 12 test scenarios


def sign_flip_test(diffs: Sequence[float]) -> float:
    """Exact two-sided p-value of the paired sign-flip permutation test (1.0 for no data)."""
    n = len(diffs)
    if n == 0:
        return 1.0
    if n > MAX_EXACT_N:
        raise ValueError(f"Exact enumeration is limited to {MAX_EXACT_N} pairs")
    observed = abs(sum(diffs))
    hits = 0
    for signs in product((1, -1), repeat=n):
        if abs(sum(s * d for s, d in zip(signs, diffs, strict=True))) >= observed - TOLERANCE:
            hits += 1
    return hits / (1 << n)


def sign_test(wins: int, losses: int) -> float:
    """Exact two-sided binomial p-value for wins against losses (ties excluded)."""
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (1 << n)
    return min(1.0, 2 * tail)


def min_wins_for_sign_test(n: int, alpha: float = 0.05) -> int | None:
    """Smallest number of wins out of n non-tied pairs with sign-test p < alpha, or None."""
    for wins in range(n // 2, n + 1):
        if sign_test(wins, n - wins) < alpha:
            return wins
    return None


def _quantile(sorted_values: Sequence[float], q: float) -> float:
    """Linear interpolation between order statistics (Hyndman and Fan type 7)."""
    h = (len(sorted_values) - 1) * q
    lo = math.floor(h)
    hi = min(lo + 1, len(sorted_values) - 1)
    return sorted_values[lo] + (h - lo) * (sorted_values[hi] - sorted_values[lo])


def bootstrap_ci(
    diffs: Sequence[float],
    resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
    level: float = 0.95,
) -> tuple[float, float] | None:
    """Percentile bootstrap interval of the mean difference, resampling scenarios with replacement."""
    if not diffs:
        return None
    rng = random.Random(seed)
    n = len(diffs)
    means = sorted(statistics.fmean(rng.choices(diffs, k=n)) for _ in range(resamples))
    alpha = (1 - level) / 2
    return _quantile(means, alpha), _quantile(means, 1 - alpha)


def d_z(diffs: Sequence[float]) -> float | None:
    """Standardised mean difference of paired data; None when undefined (n < 2 or no spread)."""
    if len(diffs) < 2:
        return None
    sd = statistics.stdev(diffs)
    return None if sd <= TOLERANCE else statistics.fmean(diffs) / sd


def holm(pvalues: Mapping[str, float]) -> dict[str, float]:
    """Holm-adjusted p-values (step-down, monotone, capped at 1)."""
    order = sorted(pvalues, key=lambda k: pvalues[k])
    m = len(order)
    adjusted: dict[str, float] = {}
    running = 0.0
    for i, key in enumerate(order):
        running = max(running, min(1.0, (m - i) * pvalues[key]))
        adjusted[key] = running
    return adjusted


def cohen_kappa(pairs: Sequence[tuple[bool, bool]]) -> float | None:
    """Cohen's kappa for two binary raters; None when undefined (no data, or chance agreement is 1)."""
    n = len(pairs)
    if n == 0:
        return None
    observed = sum(a == b for a, b in pairs) / n
    p_a = sum(a for a, _ in pairs) / n
    p_b = sum(b for _, b in pairs) / n
    expected = p_a * p_b + (1 - p_a) * (1 - p_b)
    return None if expected >= 1 - TOLERANCE else (observed - expected) / (1 - expected)


def paired_summary(before: Mapping[str, float], after: Mapping[str, float]) -> dict[str, Any]:
    """Everything the pre-registration reports for one paired measure (keys: scenario IDs)."""
    if set(before) != set(after):
        raise ValueError("Before and after must have the same scenarios")
    keys = sorted(before)
    diffs = [after[k] - before[k] for k in keys]
    wins = sum(d > TOLERANCE for d in diffs)
    losses = sum(d < -TOLERANCE for d in diffs)
    ci = bootstrap_ci(diffs)
    return {
        "n": len(keys),
        "scenarios": keys,
        "before": [before[k] for k in keys],
        "after": [after[k] for k in keys],
        "differences": diffs,
        "mean_before": statistics.fmean(before[k] for k in keys) if keys else None,
        "mean_after": statistics.fmean(after[k] for k in keys) if keys else None,
        "mean_difference": statistics.fmean(diffs) if diffs else None,
        "bootstrap_95ci": list(ci) if ci else None,
        "d_z": d_z(diffs),
        "wins": wins,
        "ties": len(diffs) - wins - losses,
        "losses": losses,
        "p_sign_flip": sign_flip_test(diffs),
        "p_sign_test": sign_test(wins, losses),
    }
