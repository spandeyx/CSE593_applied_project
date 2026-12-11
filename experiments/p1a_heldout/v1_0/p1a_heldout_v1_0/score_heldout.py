"""Score the P1A held-out evaluation (PLAN_v1_0.md, section 7). Standard library only.

Subcommands:
  agreement      two annotators' labels -> human agreement (7A) and an adjudication sheet of disagreements
  score          adjudicated gold + runner summary (+ optional FactCG decisions) -> 7B, 7C, 7D

Label files may be Google Forms response CSVs (one row per respondent; question titles start with
"[KEY]") or the offline sheet CSVs (columns sheet,key,label,context_reason,note).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import re
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "p1a_rescore" / "v1_0" / "p1a_rescore_v1_0"))
import rescore as R  # noqa: E402  (pinned in experiments/p1a_rescore/v1_0, SHA256SUMS.txt)

SEED = 20261208
RESAMPLES = 10_000
LABELS = list(R.LABELS)
SUPPORT = {"DIRECT_SUPPORT", "QUALIFIED_SUPPORT"}
H2_MIN_CALLS = 15
H2_MIN_LOWER = 0.70
KEY_RE = re.compile(r"^\[(K[0-9A-F]{6}|A\d\d)\]")


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def norm_label(v: str) -> str:
    v = (v or "").strip()
    if v.startswith("CONTEXT_REQUIRED"):
        return "CONTEXT_REQUIRED"
    return v if v in LABELS else ""


def read_labels(path: Path) -> dict[str, str]:
    """key -> six-way label, from a Forms response CSV (exactly one respondent) or a sheet CSV."""
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    head, body = rows[0], [r for r in rows[1:] if any(c.strip() for c in r)]
    if head[:3] == ["sheet", "key", "label"]:
        out = {r[1]: norm_label(r[2]) for r in body}
    else:
        if len(body) != 1:
            raise SystemExit(f"{path}: expected exactly one Forms response, found {len(body)}")
        out = {}
        for col, val in zip(head, body[0]):
            m = KEY_RE.match(col.strip())
            if m:
                out[m.group(1)] = norm_label(val)
    missing = [k for k, v in out.items() if not v]
    if missing:
        raise SystemExit(f"{path}: {len(missing)} items without a valid label, e.g. {missing[:3]}")
    return out


def read_key(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def boot(n: int) -> list[list[int]]:
    rng = random.Random(SEED)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(RESAMPLES)]


def kappa_ci(pairs: list[tuple[str, str]], b: list[list[int]]) -> list[float] | None:
    ks = [k for k in (R.kappa([pairs[j] for j in idx]) for idx in b) if k is not None]
    return [R.percentile(ks, 0.025), R.percentile(ks, 0.975)] if ks else None


def macro_f1(pairs: list[tuple[str, str]]) -> float:
    labels = sorted({a for a, _ in pairs} | {b for _, b in pairs})
    f1s = []
    for l in labels:
        tp = sum(a == l and b == l for a, b in pairs)
        fp = sum(a != l and b == l for a, b in pairs)
        fn = sum(a == l and b != l for a, b in pairs)
        f1s.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return sum(f1s) / len(f1s)


def lvl1(x: str) -> str:
    return R.LEVEL1[x]


# ------------------------------------------------------------------ 7A

def agreement(a: dict[str, str], b: dict[str, str], keys: list[str]) -> dict:
    if set(a) != set(keys) or set(b) != set(keys):
        raise SystemExit("annotator label keys do not match the held-out keys")
    bt = boot(len(keys))
    out = {}
    for name, f, classes in (("six_way", lambda x: x, LABELS),
                             ("level1", lvl1, ["SUPPORTED", "NOT_SUPPORTED", "CONTEXT_REQUIRED"])):
        pairs = [(f(a[k]), f(b[k])) for k in keys]
        agree = sum(x == y for x, y in pairs)
        out[name] = {"n": len(pairs), "agree": agree, "agreement": agree / len(pairs),
                     "agreement_wilson95": R.wilson(agree, len(pairs)), "kappa": R.kappa(pairs),
                     "kappa_bootstrap95": kappa_ci(pairs, bt), "ac1": R.ac1(pairs, classes)}
    dis = Counter()
    for k in keys:
        if a[k] != b[k]:
            dis[" vs ".join(sorted((a[k], b[k])))] += 1
    out["disagreements_by_label_pair"] = dict(dis.most_common())
    out["annotator_label_counts"] = {"A": dict(Counter(a.values())), "B": dict(Counter(b.values()))}
    return out


# ------------------------------------------------------------------ 7B-7D

def precision_block(pred_support: dict[str, bool], gold: dict[str, str], keys: list[str]) -> dict:
    calls = [k for k in keys if pred_support[k]]
    right = sum(gold[k] in SUPPORT for k in calls)
    gold_sup = [k for k in keys if gold[k] in SUPPORT]
    cov = sum(pred_support[k] for k in gold_sup)
    return {"calls": len(calls), "correct": right,
            "precision": right / len(calls) if calls else None, "precision_wilson95": R.wilson(right, len(calls)),
            "gold_supported": len(gold_sup), "coverage": cov / len(gold_sup) if gold_sup else None,
            "coverage_wilson95": R.wilson(cov, len(gold_sup))}


def score(gold: dict[str, str], key_rows: list[dict], summary: Path, factcg: dict[str, bool] | None,
          human_l1_kappa: float | None) -> dict:
    keys = sorted(gold)
    by_key = {r["key"]: r for r in key_rows}
    if set(by_key) != set(keys):
        raise SystemExit("gold keys do not match the stratum key")
    item_to_key = {r["item_id"]: r["key"] for r in key_rows}
    model = R.model_labels(R.read_model(summary), set(item_to_key))
    m = {item_to_key[i]: v for i, v in model["M"].items()}
    d = {item_to_key[i]: v for i, v in model["D"].items()}
    judges_support = {"M": {k: m[k] in SUPPORT for k in keys}, "D": {k: d[k] in SUPPORT for k in keys},
                      "M_and_D": {k: m[k] in SUPPORT and d[k] in SUPPORT for k in keys}}
    if factcg is not None:
        if set(factcg) != set(keys):
            raise SystemExit("FactCG decisions do not cover the held-out keys")
        judges_support["FactCG"] = factcg

    res: dict = {"n_items": len(keys), "gold_counts": dict(Counter(gold.values())),
                 "invalid_model": {"M": sum(v == R.INVALID for v in m.values()), "D": sum(v == R.INVALID for v in d.values())}}

    # 7B: protocol decision rule.
    pm = [(gold[k], m[k]) for k in keys]
    pd = [(gold[k], d[k]) for k in keys]
    bt = boot(len(keys))
    diffs = [macro_f1([pd[j] for j in idx]) - macro_f1([pm[j] for j in idx]) for idx in bt]
    neg = [k for k in keys if gold[k] in {"CHALLENGES", "RELATED_ONLY", "NO_SUPPORT"}]
    fs = {j: sum(lab[k] in SUPPORT for k in neg) for j, lab in (("M", m), ("D", d))}
    ci = [R.percentile(diffs, 0.025), R.percentile(diffs, 0.975)]
    f1m, f1d = macro_f1(pm), macro_f1(pd)
    if f1d > f1m and ci[0] > 0 and fs["D"] <= fs["M"]:
        verdict = "decomposition improved adjudication"
    elif f1d > f1m:
        verdict = "inconclusive"
    else:
        verdict = "not supported"
    res["protocol_rule_7B"] = {"macro_f1": {"M": f1m, "D": f1d}, "difference_D_minus_M": f1d - f1m,
                               "difference_bootstrap95": ci,
                               "false_support": {j: {"k": fs[j], "n": len(neg), "wilson95": R.wilson(fs[j], len(neg))} for j in fs},
                               "verdict": verdict}

    # 7C: H2.
    h2 = precision_block(judges_support["M"], gold, keys)
    if h2["calls"] < H2_MIN_CALLS:
        h2v = "inconclusive (too few calls)"
    elif h2["precision_wilson95"][0] >= H2_MIN_LOWER:
        h2v = "supported"
    else:
        h2v = "not supported"
    res["H2_7C"] = {**h2, "rule": f">= {H2_MIN_CALLS} calls and Wilson lower bound >= {H2_MIN_LOWER}", "verdict": h2v}

    # 7D: secondary.
    subsets = {"all": keys, "without_other_work": [k for k in keys if by_key[k]["stratum"] != "other_work_random"]}
    for s in ("retrieved", "same_work_random", "other_work_random"):
        subsets[s] = [k for k in keys if by_key[k]["stratum"] == s]
    sec: dict = {"human_level1_kappa_ceiling": human_l1_kappa}
    for sname, ks in subsets.items():
        block = {"n": len(ks), "precision_coverage": {j: precision_block(js, gold, ks) for j, js in judges_support.items()}}
        for j, lab in (("M", m), ("D", d)):
            p1 = [(lvl1(gold[k]), lvl1(lab[k])) for k in ks]
            p2 = [(lvl1(gold[k]), lvl1(lab[k])) for k in ks if gold[k] != "CONTEXT_REQUIRED"]
            block[f"{j}_level1_kappa"] = R.kappa(p1)
            block[f"{j}_level2_kappa"] = R.kappa(p2)
            if sname == "all":
                block[f"{j}_level1_kappa_bootstrap95"] = kappa_ci(p1, boot(len(p1)))
                block[f"{j}_six_way_confusion"] = R.confusion([(gold[k], lab[k]) for k in ks], LABELS, LABELS + [R.INVALID])
        sec[sname] = block
    res["secondary_7D"] = sec
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("agreement")
    g.add_argument("--a", type=Path, required=True)
    g.add_argument("--b", type=Path, required=True)
    g.add_argument("--key", type=Path, required=True)
    g.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("--gold", type=Path, required=True, help="adjudication CSV with columns key,final_label")
    s.add_argument("--key", type=Path, required=True)
    s.add_argument("--summary", type=Path, required=True, help="runner summary CSV for the held-out run")
    s.add_argument("--factcg", type=Path, help="CSV key,supported (1/0), threshold frozen on the development set")
    s.add_argument("--agreement", type=Path, help="agreement JSON from the agreement step (for the human ceiling)")
    s.add_argument("--out", type=Path, required=True)
    a = ap.parse_args(argv)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    a.out.mkdir(parents=True, exist_ok=True)
    key_rows = read_key(a.key)
    keys = sorted(r["key"] for r in key_rows)
    if a.cmd == "agreement":
        la, lb = read_labels(a.a), read_labels(a.b)
        res = {"what": "P1A held-out v1.0, human agreement before adjudication (PLAN 7A)", "created_utc": stamp,
               "inputs": {"a": [str(a.a), sha256(a.a)], "b": [str(a.b), sha256(a.b)], "key": [str(a.key), sha256(a.key)]},
               **agreement(la, lb, keys)}
        (a.out / f"agreement_{stamp}.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
        with (a.out / f"adjudication_sheet_{stamp}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["key", "label_A", "label_B", "final_label", "note"])
            for k in keys:
                w.writerow([k, la[k], lb[k], la[k] if la[k] == lb[k] else "", ""])
        print(json.dumps({k: res[k] for k in ("six_way", "level1")}, indent=1))
        return 0
    with a.gold.open(encoding="utf-8-sig", newline="") as f:
        gold = {r["key"]: norm_label(r["final_label"]) for r in csv.DictReader(f)}
    if any(not v for v in gold.values()):
        raise SystemExit("gold has items without a final label")
    fc = None
    if a.factcg:
        with a.factcg.open(encoding="utf-8", newline="") as f:
            fc = {r["key"]: r["supported"].strip() == "1" for r in csv.DictReader(f)}
    ceiling = None
    if a.agreement:
        ceiling = json.loads(a.agreement.read_text(encoding="utf-8"))["level1"]["kappa"]
    res = {"what": "P1A held-out v1.0 scores (PLAN 7B-7D)", "created_utc": stamp,
           "inputs": {"gold": [str(a.gold), sha256(a.gold)], "summary": [str(a.summary), sha256(a.summary)],
                      "key": [str(a.key), sha256(a.key)]},
           **score(gold, key_rows, a.summary, fc, ceiling)}
    (a.out / f"scores_{stamp}.json").write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"7B": res["protocol_rule_7B"]["verdict"], "H2": res["H2_7C"]["verdict"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
