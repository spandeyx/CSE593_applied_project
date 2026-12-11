"""Evaluation of the support checkers on the labelled set (PROTOCOL_v1_1.md section 7).

Inputs: the blind items (`labelling/support_items_v1_0.jsonl`), the key (`labelling/pairs_key_v1_0.json`),
the natural pairs (`pairs_natural.jsonl`), the constructed items and the labels. NOT A CLAIM items are
left out of the measures; NOT SUPPORTED and CONTRADICTED count as unsupported.

Labels (v1.1). The student labels a subset of 40 items (`labelling/student_subset_v1_0.json`) and
ChatGPT labels every item. Cohen's kappa on the subset, over three categories (supported,
unsupported, not a claim), decides the reference: above 0.60, ChatGPT's labels on all items;
otherwise the student's labels on the subset. The measures against the other labels are reported
beside them. Without ChatGPT labels, the student's labels must cover every item (the v1.0 design).

Reported for each checker (MiniCheck-FT5, FactCG, the NLI model) and two baselines (accept all;
lexical overlap: supported if at least half of the claim's content terms are in the premise), at
the fixed threshold 0.5, for each set of labels:

- natural items: balanced accuracy, precision and recall of the unsupported class (Wilson 95%
  intervals) and the confusion counts;
- constructed items, by type: the share flagged as unsupported (Wilson 95%);
- the NLI model's contradiction probability on the CONTRADICTED items (second opinion only).

The runtime checker is the candidate with the higher balanced accuracy on the natural items of the
reference; a difference under 0.02 goes to MiniCheck. Speed: the time to check all cited sentences
of one answer (as at run time), on the CPU, for every natural item of the sheet: the first answer
after loading (cold) and the median and 95th percentile of the others (warm). Speed does not
depend on the labels.
"""

from __future__ import annotations

import json
import statistics
import time
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .checker_set import CONSTRUCTED_TYPES, LABELS, read_jsonl
from .stats import balanced_accuracy, cohen_kappa, wilson

THRESHOLD = 0.5
TIE_MARGIN = 0.02
KAPPA_MIN = 0.60  # PROTOCOL_v1_1.md section 7: the reference is ChatGPT's labels only above this
CANDIDATES = ("minicheck", "factcg")
UNSUPPORTED = ("NOT_SUPPORTED", "CONTRADICTED")
COLLAPSED = ("SUPPORTED", "UNSUPPORTED", "NOT_A_CLAIM")
BASELINES = ("accept_all", "lexical_overlap")


def read_labels(path: Path) -> dict[str, str]:
    """Item -> label from a saved labels file (the sheet's or the ChatGPT import's); unlabelled items left out."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    labels = {k: v["label"] for k, v in data["labels"].items() if v.get("label")}
    bad = sorted({v for v in labels.values() if v not in LABELS})
    if bad:
        raise ValueError(f"Unknown labels in {path}: {bad}")
    return labels


def collapse(label: str) -> str:
    return "UNSUPPORTED" if label in UNSUPPORTED else label


def lexical_overlap(premise: str, claim: str, words: Callable[[str], list[str]]) -> float:
    """Share of the claim's distinct content terms that occur in the premise."""
    terms = set(words(claim))
    return len(terms & set(words(premise))) / len(terms) if terms else 1.0


def score_items(
    items: Sequence[dict], checkers: dict[str, Any], words: Callable[[str], list[str]]
) -> dict[str, dict[str, float]]:
    """Item -> score name -> score, for the baselines, every checker and the contradiction heads."""
    pairs = [(it["premise"], it["claim"]) for it in items]
    columns: dict[str, list[float]] = {"accept_all": [1.0] * len(items)}
    columns["lexical_overlap"] = [lexical_overlap(p, c, words) for p, c in pairs]
    for name, checker in checkers.items():
        columns[name] = list(checker.score(pairs))
        if hasattr(checker, "contradiction"):
            columns[name + "_contradiction"] = list(checker.contradiction(pairs))
    return {it["item"]: {name: col[i] for name, col in columns.items()} for i, it in enumerate(items)}


def labelled_rows(
    items: Sequence[dict],
    labels: dict[str, str],
    key: dict[str, dict],
    scores: dict[str, dict[str, float]],
    ids: Iterable[str] | None = None,
) -> list[dict]:
    """Rows for the items in `ids` (every item if None), each of which must be labelled; NOT A CLAIM left out."""
    wanted = None if ids is None else set(ids)
    chosen = [it for it in items if wanted is None or it["item"] in wanted]
    if wanted is not None and len(chosen) != len(wanted):
        raise ValueError(f"Subset items not in the sheet: {sorted(wanted - {it['item'] for it in chosen})[:5]}")
    missing = [it["item"] for it in chosen if it["item"] not in labels]
    if missing:
        raise ValueError(f"{len(missing)} items have no label, first {missing[:5]}")
    rows = []
    for it in chosen:
        label = labels[it["item"]]
        if label == "NOT_A_CLAIM":
            continue
        rows.append({**it, **key[it["item"]], "label": label, "supported": label == "SUPPORTED",
                     "scores": scores[it["item"]]})  # fmt: skip
    return rows


def summarise(rows: Sequence[dict], names: Sequence[str], constructed_types: dict[str, str]) -> dict[str, Any]:
    natural = [r for r in rows if r["origin"] == "natural"]
    built = [r for r in rows if r["origin"] == "constructed"]
    out: dict[str, Any] = {
        "threshold": THRESHOLD,
        "n_natural": len(natural),
        "n_natural_unsupported": sum(not r["supported"] for r in natural),
        "n_constructed": len(built),
        "natural": {},
        "constructed": {},
    }
    for name in [n for n in names if not n.endswith("_contradiction")]:
        out["natural"][name] = balanced_accuracy(
            [r["supported"] for r in natural], [r["scores"][name] >= THRESHOLD for r in natural]
        )
        by_type = {}
        for t in CONSTRUCTED_TYPES:
            of_type = [r for r in built if constructed_types.get(r["source_id"]) == t]
            flagged = sum(r["scores"][name] < THRESHOLD for r in of_type)
            by_type[t] = {"n": len(of_type), "labelled_unsupported": sum(not r["supported"] for r in of_type),
                          "flagged": flagged, "flagged_share": flagged / len(of_type) if of_type else None,
                          "flagged_wilson": wilson(flagged, len(of_type))}  # fmt: skip
        out["constructed"][name] = by_type
    contra = [r for r in rows if r["label"] == "CONTRADICTED"]
    for name in [n for n in names if n.endswith("_contradiction")]:
        hits = sum(r["scores"][name] >= THRESHOLD for r in contra)
        out[name] = {"n_contradicted": len(contra), "flagged": hits, "flagged_wilson": wilson(hits, len(contra))}
    out["choice"] = choose([c for c in CANDIDATES if c in names], out["natural"])
    return out


def choose(candidates: Sequence[str], natural: dict[str, dict]) -> dict[str, Any]:
    """Higher balanced accuracy wins; within TIE_MARGIN, MiniCheck."""
    bacc = {c: natural[c]["balanced_accuracy"] for c in candidates}
    if not bacc or any(v is None for v in bacc.values()):
        return {"runtime_checker": None, "reason": "balanced accuracy undefined", "bacc": bacc}
    best = max(bacc, key=lambda c: bacc[c])
    if "minicheck" in bacc and bacc[best] - bacc["minicheck"] < TIE_MARGIN:
        return {"runtime_checker": "minicheck", "reason": f"within {TIE_MARGIN} of the best", "bacc": bacc}
    return {"runtime_checker": best, "reason": "highest balanced accuracy", "bacc": bacc}


def agreement(student: dict[str, str], chatgpt: dict[str, str], ids: Sequence[str]) -> dict[str, Any]:
    """Cohen's kappa of the two labellers on the subset: three categories (primary) and four labels."""
    a, b = [student[i] for i in ids], [chatgpt[i] for i in ids]
    return {
        "n": len(ids),
        "three_categories": cohen_kappa([collapse(x) for x in a], [collapse(x) for x in b], COLLAPSED),
        "four_labels": cohen_kappa(a, b, LABELS),
        "rows_are": "student",
        "columns_are": "chatgpt",
    }


def reference(agree: dict[str, Any]) -> dict[str, Any]:
    """PROTOCOL_v1_1.md section 7: ChatGPT's labels on all items only if kappa is above KAPPA_MIN."""
    kappa = agree["three_categories"]["kappa"]
    if kappa is not None and kappa > KAPPA_MIN:
        return {"reference": "chatgpt_all", "reason": f"kappa {kappa:.3f} > {KAPPA_MIN}"}
    shown = "undefined" if kappa is None else f"{kappa:.3f}"
    return {"reference": "student_subset", "reason": f"kappa {shown} not above {KAPPA_MIN}"}


def timing(groups: Sequence[Sequence[tuple[str, str]]], checker: Any) -> dict[str, Any]:
    """Seconds to check each answer's sentences in one call: the first (cold) and the rest (warm)."""
    times = []
    for pairs in groups:
        t0 = time.perf_counter()
        checker.score(list(pairs))
        times.append(time.perf_counter() - t0)
    warm = sorted(times[1:])
    p95 = warm[min(len(warm) - 1, round(0.95 * (len(warm) - 1)))] if warm else None
    return {
        "answers": len(times),
        "cold_first_answer_seconds": round(times[0], 3) if times else None,
        "warm_median_seconds": round(statistics.median(warm), 3) if warm else None,
        "warm_p95_seconds": round(p95, 3) if p95 is not None else None,
    }


def answer_groups(
    items: Sequence[dict], key: dict[str, dict], natural_pairs: dict[str, dict]
) -> list[list[tuple[str, str]]]:
    """The natural sentences of the sheet grouped by the draft they first came from, in draft order."""
    groups: dict[int, list[tuple[str, str]]] = {}
    for it in items:
        k = key[it["item"]]
        if k["origin"] != "natural":
            continue
        draft = natural_pairs[k["source_id"]]["seen"][0]["draft"]
        groups.setdefault(draft, []).append((it["premise"], it["claim"]))
    return [groups[d] for d in sorted(groups)]


def report(result: dict[str, Any]) -> str:
    ref = result["reference"]
    lines = ["# I-1 support checker evaluation", "",
             f"Reference labels: **{ref['reference']}** ({ref['reason']}).", ""]  # fmt: skip
    agree = result.get("agreement")
    if agree:
        three, four = agree["three_categories"], agree["four_labels"]

        def num(v: float | None) -> str:
            return "n/a" if v is None else f"{v:.3f}"

        lines += ["## Agreement on the student subset", "",
                  f"{agree['n']} items. Cohen's kappa, three categories: {num(three['kappa'])} "
                  f"(raw agreement {num(three['observed'])}, chance {num(three['expected'])}). "
                  f"Four labels: {num(four['kappa'])} (raw agreement {num(four['observed'])}).", "",
                  "| Student \\ ChatGPT | " + " | ".join(COLLAPSED) + " |",
                  "|---|" + "---|" * len(COLLAPSED)]  # fmt: skip
        for r in COLLAPSED:
            lines.append(f"| {r} | " + " | ".join(str(three["table"][r][c]) for c in COLLAPSED) + " |")
        lines.append("")

    def pct(v: float | None, ci: Sequence[float] | None) -> str:
        if v is None:
            return "n/a"
        return f"{v:.3f} [{ci[0]:.2f}, {ci[1]:.2f}]" if ci else f"{v:.3f}"

    order = [ref["reference"], *[k for k in result["summaries"] if k != ref["reference"]]]
    for label_set in order:
        s = result["summaries"][label_set]
        role = "reference" if label_set == ref["reference"] else "reported beside the reference"
        lines += [f"## Labels: {label_set} ({role})", "",
                  f"Natural items: {s['n_natural']} ({s['n_natural_unsupported']} unsupported); "
                  f"constructed: {s['n_constructed']}. Threshold {s['threshold']}.", "",
                  "| Checker | BAcc | Unsupported recall (95%) | Unsupported precision (95%) "
                  "| Confusion (TP/FN/TN/FP) |", "|---|---|---|---|---|"]  # fmt: skip
        for name, m in s["natural"].items():
            c = m["confusion"]
            bacc = "n/a" if m["balanced_accuracy"] is None else f"{m['balanced_accuracy']:.3f}"
            counts = "/".join(str(c[k]) for k in ("unsupported_flagged", "unsupported_passed", "supported_passed",
                                                  "supported_flagged"))  # fmt: skip
            lines.append(
                f"| {name} | {bacc} | {pct(m['unsupported_recall'], m['unsupported_recall_wilson'])} | "
                f"{pct(m['unsupported_precision'], m['unsupported_precision_wilson'])} | {counts} |"
            )
        lines += ["", "Constructed hard negatives, flagged / n:", ""]
        lines += ["| Checker | " + " | ".join(CONSTRUCTED_TYPES) + " |", "|---|" + "---|" * len(CONSTRUCTED_TYPES)]
        for name, by_type in s["constructed"].items():
            lines.append(f"| {name} | " + " | ".join(f"{v['flagged']}/{v['n']}" for v in by_type.values()) + " |")
        lines.append("")
    ch = result["choice"]
    lines += [f"**Runtime checker:** {ch['runtime_checker']} ({ch['reason']}, on the reference labels).", ""]
    if result.get("timing"):
        lines += ["## Speed (CPU, seconds per answer)", "", "| Checker | Answers | Cold | Warm median | Warm p95 |",
                  "|---|---|---|---|---|"]  # fmt: skip
        for name, t in result["timing"].items():
            lines.append(
                f"| {name} | {t['answers']} | {t['cold_first_answer_seconds']} | {t['warm_median_seconds']} | "
                f"{t['warm_p95_seconds']} |"
            )
    return "\n".join(lines) + "\n"


def write(result: dict[str, Any], out_root: Path) -> Path:
    out = Path(out_root) / ("eval_" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ"))
    out.mkdir(parents=True, exist_ok=False)
    with (out / "checker_rows.jsonl").open("x", encoding="utf-8") as f:
        for r in result["rows"]:
            row = {**r, "scores": {k: round(v, 6) for k, v in r["scores"].items()}}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    body = {k: v for k, v in result.items() if k != "rows"}
    (out / "checker_result.json").write_text(json.dumps(body, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "checker_report.md").write_text(report(result), encoding="utf-8")
    return out


def evaluate(
    items_path: Path,
    key_path: Path,
    pairs_path: Path,
    constructed_path: Path | None,
    checkers: dict[str, Any],
    words: Callable[[str], list[str]],
    student_labels_path: Path,
    chatgpt_labels_path: Path | None = None,
    subset_path: Path | None = None,
    speed: bool = True,
) -> dict[str, Any]:
    items = read_jsonl(items_path)
    key = json.loads(Path(key_path).read_text(encoding="utf-8"))
    natural_pairs = {p["pair_id"]: p for p in read_jsonl(pairs_path)}
    constructed = read_jsonl(constructed_path) if constructed_path else []
    types = {c["item_id"]: c["type"] for c in constructed}
    student = read_labels(student_labels_path)
    chatgpt = read_labels(chatgpt_labels_path) if chatgpt_labels_path else None
    timings = {}
    if speed:  # first, so that the first answer is the first call after loading (cold)
        groups = answer_groups(items, key, natural_pairs)
        timings = {n: timing(groups, c) for n, c in checkers.items() if n in CANDIDATES}
    scores = score_items(items, checkers, words)
    names = list(next(iter(scores.values()))) if scores else list(BASELINES)
    agree = None
    if chatgpt is None:  # v1.0: the student labels every item
        summaries = {"student_all": summarise(labelled_rows(items, student, key, scores), names, types)}
        ref = {"reference": "student_all", "reason": "no ChatGPT labels: the student labelled every item"}
    else:
        if subset_path is None:
            raise ValueError("ChatGPT labels need the student subset file")
        subset = json.loads(Path(subset_path).read_text(encoding="utf-8"))["items"]
        summaries = {
            "chatgpt_all": summarise(labelled_rows(items, chatgpt, key, scores), names, types),
            "student_subset": summarise(labelled_rows(items, student, key, scores, ids=subset), names, types),
        }
        agree = agreement(student, chatgpt, subset)
        ref = reference(agree)
    out_rows = []
    for it in items:
        k = key[it["item"]]
        row = {**it, **k, "student_label": student.get(it["item"]),
               "chatgpt_label": chatgpt.get(it["item"]) if chatgpt else None, "scores": scores[it["item"]]}  # fmt: skip
        if k["origin"] == "natural":
            row["systems"] = sorted({s["system"] for s in natural_pairs[k["source_id"]]["seen"]})
        out_rows.append(row)
    return {
        "rows": out_rows,
        "agreement": agree,
        "reference": ref,
        "summaries": summaries,
        "choice": summaries[ref["reference"]]["choice"],
        "timing": timings,
    }
