"""P1A calibration re-score v1.0 (see PLAN_v1_0.md).

Re-analyses the existing v0.5.2 calibration run with a two-stage label
scheme and confidence intervals. Reads the human labels and the model's
summary CSV or judgments JSONL; runs no model. Standard library only.

    python3 rescore.py --human <human.csv> --model <summary.csv|judgments.jsonl> --out <dir>
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HUMAN_SHA256 = "918627082b5c2755bca23dd5701a16948d9bac6657af592a60204db7dc15dbc4"
SEED = 20261207
RESAMPLES = 10_000
CONDITIONS = ("M", "D")
LABELS = ("DIRECT_SUPPORT", "QUALIFIED_SUPPORT", "CONTEXT_REQUIRED",
          "CHALLENGES", "RELATED_ONLY", "NO_SUPPORT")
INVALID = "INVALID"
# Reproduction gate: the study's published six-label figures.
EXPECTED = {"M": (16, 0.226), "D": (18, 0.273)}
N_ITEMS = 41

LEVEL1 = {"DIRECT_SUPPORT": "SUPPORTED", "QUALIFIED_SUPPORT": "SUPPORTED",
          "RELATED_ONLY": "NOT_SUPPORTED", "NO_SUPPORT": "NOT_SUPPORTED",
          "CHALLENGES": "NOT_SUPPORTED", "CONTEXT_REQUIRED": "CONTEXT_REQUIRED",
          INVALID: INVALID}
STRENGTH = {"DIRECT_SUPPORT": "DIRECT", "QUALIFIED_SUPPORT": "QUALIFIED"}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_human(path: Path) -> dict[str, str]:
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out = {r["item_id"]: r["human_semantic_label"] for r in rows}
    bad = [v for v in out.values() if v not in LABELS]
    if bad or len(out) != len(rows):
        raise SystemExit(f"human file: bad labels {bad} or duplicate item ids")
    return out


def read_model(path: Path) -> list[dict[str, str]]:
    if path.suffix == ".jsonl":
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    else:
        with path.open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
    return [{k: ("" if r.get(k) is None else str(r.get(k))) for k in
             ("item_id", "condition", "final_label", "final_context_level", "workflow_status")}
            for r in rows]


def c0_label(row: dict[str, str]) -> str:
    """The study's rule (§7): escalation past C0 counts as CONTEXT_REQUIRED."""
    if row["final_context_level"] in ("C1", "C2"):
        return "CONTEXT_REQUIRED"
    label = row["final_label"]
    return label if label in LABELS else INVALID


def model_labels(rows: list[dict[str, str]], items: set[str]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {c: {} for c in CONDITIONS}
    for r in rows:
        if r["condition"] not in CONDITIONS:
            continue
        if r["item_id"] in out[r["condition"]]:
            raise SystemExit(f"duplicate model row {r['condition']} {r['item_id']}")
        out[r["condition"]][r["item_id"]] = c0_label(r)
    for c in CONDITIONS:
        if set(out[c]) != items:
            missing = sorted(items - set(out[c]))
            extra = sorted(set(out[c]) - items)
            raise SystemExit(f"condition {c}: item sets differ; missing {missing[:3]}, extra {extra[:3]}")
    return out


# ---------------------------------------------------------------- statistics

def wilson(k: int, n: int, z: float = 1.959963984540054) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def kappa(pairs: list[tuple[str, str]]) -> float | None:
    n = len(pairs)
    if n == 0:
        return None
    po = sum(a == b for a, b in pairs) / n
    ha = Counter(a for a, _ in pairs)
    mb = Counter(b for _, b in pairs)
    pe = sum(ha[c] * mb[c] for c in set(ha) | set(mb)) / (n * n)
    if pe == 1:
        return None
    return (po - pe) / (1 - pe)


def ac1(pairs: list[tuple[str, str]], classes: list[str]) -> float | None:
    """Gwet's AC1 for two raters over the given classes."""
    n = len(pairs)
    q = len(classes)
    if n == 0 or q < 2:
        return None
    po = sum(a == b for a, b in pairs) / n
    counts = Counter()
    for a, b in pairs:
        counts[a] += 1
        counts[b] += 1
    pe = sum((counts[c] / (2 * n)) * (1 - counts[c] / (2 * n)) for c in classes) / (q - 1)
    if pe == 1:
        return None
    return (po - pe) / (1 - pe)


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar: binomial(b + c, 0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def percentile(xs: list[float], q: float) -> float:
    s = sorted(xs)
    i = (len(s) - 1) * q
    lo, hi = math.floor(i), math.ceil(i)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def bootstrap_indices(n: int) -> list[list[int]]:
    rng = random.Random(SEED)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(RESAMPLES)]


def confusion(pairs: list[tuple[str, str]], rows: list[str], cols: list[str]) -> dict[str, dict[str, int]]:
    m = {r: {c: 0 for c in cols} for r in rows}
    for a, b in pairs:
        m.setdefault(a, {c: 0 for c in cols})
        m[a].setdefault(b, 0)
        m[a][b] += 1
    return m


# ---------------------------------------------------------------- analysis

def level_pairs(human: dict[str, str], model: dict[str, str], items: list[str], level: int) -> list[tuple[str, str, str]]:
    out = []
    for i in items:
        h, m = human[i], model[i]
        if level == 1:
            out.append((i, LEVEL1[h], LEVEL1[m]))
        elif level == 2:
            if h == "CONTEXT_REQUIRED":
                continue
            out.append((i, LEVEL1[h], LEVEL1[m]))
        elif level == 3:
            if h in STRENGTH and m in STRENGTH:
                out.append((i, STRENGTH[h], STRENGTH[m]))
    return out


def summarise(triples: list[tuple[str, str, str]], classes: list[str], boot: list[list[int]] | None) -> dict:
    pairs = [(a, b) for _, a, b in triples]
    n = len(pairs)
    k = sum(a == b for a, b in pairs)
    hum = Counter(a for a, _ in pairs)
    base_cls, base_k = (hum.most_common(1)[0] if hum else ("", 0))
    res = {
        "n": n,
        "agree": k,
        "agreement": k / n if n else None,
        "agreement_wilson95": wilson(k, n),
        "kappa": kappa(pairs),
        "ac1": ac1(pairs, classes),
        "baseline_class": base_cls,
        "baseline_agreement": base_k / n if n else None,
        "human_counts": dict(hum),
        "model_counts": dict(Counter(b for _, b in pairs)),
        "confusion_human_rows": confusion(pairs, classes, classes + [INVALID]),
    }
    if boot is not None and n:
        ks, skipped = [], 0
        for idx in boot:
            v = kappa([pairs[j] for j in idx])
            if v is None:
                skipped += 1
            else:
                ks.append(v)
        res["kappa_bootstrap95"] = [percentile(ks, 0.025), percentile(ks, 0.975)] if ks else None
        res["kappa_bootstrap_skipped"] = skipped
    return res


def run(human_path: Path, model_path: Path) -> dict:
    hsha = sha256(human_path)
    if hsha != HUMAN_SHA256:
        raise SystemExit(f"human file SHA-256 {hsha} != pinned {HUMAN_SHA256}")
    human = read_human(human_path)
    items = sorted(human)
    if len(items) != N_ITEMS:
        raise SystemExit(f"expected {N_ITEMS} human items, got {len(items)}")
    model = model_labels(read_model(model_path), set(items))

    # Reproduction gate (PLAN §4).
    gate = {}
    for c in CONDITIONS:
        pairs = [(human[i], model[c][i]) for i in items]
        k = sum(a == b for a, b in pairs)
        kap = kappa(pairs)
        ok = k == EXPECTED[c][0] and kap is not None and round(kap, 3) == EXPECTED[c][1]
        gate[c] = {"agree": k, "kappa": kap, "expected": EXPECTED[c], "pass": ok}
    result: dict = {
        "what": "P1A v0.5.2 calibration re-score v1.0 (PLAN_v1_0.md)",
        "created_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "inputs": {"human": {"path": str(human_path), "sha256": hsha},
                   "model": {"path": str(model_path), "sha256": sha256(model_path)}},
        "reproduction_gate": gate,
    }
    if not all(g["pass"] for g in gate.values()):
        result["stopped"] = "reproduction gate failed; nothing else computed"
        return result

    boot = bootstrap_indices(N_ITEMS)
    six = list(LABELS)
    l1 = ["SUPPORTED", "NOT_SUPPORTED", "CONTEXT_REQUIRED"]
    l2 = ["SUPPORTED", "NOT_SUPPORTED"]
    l3 = ["DIRECT", "QUALIFIED"]
    result["conditions"] = {}
    for c in CONDITIONS:
        six_pairs = [(i, human[i], model[c][i]) for i in items]
        t1 = level_pairs(human, model[c], items, 1)
        t2 = level_pairs(human, model[c], items, 2)
        t3 = level_pairs(human, model[c], items, 3)
        r = {
            "six_labels": summarise(six_pairs, six, None),
            "level1_three_way": summarise(t1, l1, boot),
            # Levels 2 and 3 use subsets, so they are resampled within the subset.
            "level2_support": summarise(t2, l2, bootstrap_indices(len(t2)) if t2 else None),
            "level3_strength": summarise(t3, l3, bootstrap_indices(len(t3)) if t3 else None),
            "model_challenges_labels": sum(1 for i in items if model[c][i] == "CHALLENGES"),
            "model_invalid": sum(1 for i in items if model[c][i] == INVALID),
        }
        hn = [(a, b) for _, a, b in t2 if a == "NOT_SUPPORTED"]
        hs = [(a, b) for _, a, b in t2 if a == "SUPPORTED"]
        fs = sum(b == "SUPPORTED" for _, b in hn)
        ms = sum(b != "SUPPORTED" for _, b in hs)
        r["level2_support"]["false_support"] = {"k": fs, "n": len(hn), "rate": fs / len(hn) if hn else None,
                                                "wilson95": wilson(fs, len(hn))}
        r["level2_support"]["missed_support"] = {"k": ms, "n": len(hs), "rate": ms / len(hs) if hs else None,
                                                 "wilson95": wilson(ms, len(hs))}
        result["conditions"][c] = r

    # Prompt comparison (PLAN §6.7).
    comp = {}
    for name, level in (("level1_three_way", 1), ("level2_support", 2)):
        tm = {i: a == b for i, a, b in level_pairs(human, model["M"], items, level)}
        td = {i: a == b for i, a, b in level_pairs(human, model["D"], items, level)}
        ids = sorted(tm)
        b = sum(tm[i] and not td[i] for i in ids)   # M right, D wrong
        cc = sum(td[i] and not tm[i] for i in ids)  # D right, M wrong
        diffs = [int(td[i]) - int(tm[i]) for i in ids]
        bs = [sum(diffs[j] for j in idx) / len(ids) for idx in bootstrap_indices(len(ids))]
        comp[name] = {"n": len(ids), "M_right_D_wrong": b, "D_right_M_wrong": cc,
                      "mcnemar_exact_p": mcnemar_exact(b, cc),
                      "difference_D_minus_M": sum(diffs) / len(ids),
                      "difference_bootstrap95": [percentile(bs, 0.025), percentile(bs, 0.975)]}
    result["prompt_comparison"] = comp
    result["settings"] = {"seed": SEED, "resamples": RESAMPLES}
    return result


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--human", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    res = run(a.human, a.model)
    a.out.mkdir(parents=True, exist_ok=True)
    stamp = res["created_utc"].replace("-", "").replace(":", "")
    path = a.out / f"rescore_{stamp}.json"
    path.write_text(json.dumps(res, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    print(path)
    for c, g in res["reproduction_gate"].items():
        print(f"gate {c}: agree {g['agree']}/41 kappa {g['kappa']:.4f} expected {g['expected']} pass={g['pass']}")
    return 0 if "stopped" not in res else 2


if __name__ == "__main__":
    sys.exit(main())
