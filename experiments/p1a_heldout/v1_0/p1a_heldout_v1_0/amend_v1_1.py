"""Amendment v1.1 (AMENDMENT_v1_1.md): 120 same-work items for judges M and D. Standard library only.

  subset   frozen held-out files -> 120-item versions for the Sol run and for the frozen scorer
  factcg   FactCG decisions on all 144 items -> results on 144 and per stratum, plus the 120-item decisions file

The analyses themselves are the frozen score_heldout.py, run unchanged on the 120-item files.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import score_heldout as S  # noqa: E402  (frozen; SHA256SUMS.txt)

R = S.R
BASE = Path("results/p1a_heldout_v1_0")
PINS = {   # frozen before this amendment
    "labels/annotator_A.csv": "f20e5b8ef42df6f10d8e0157a150bfb02f6effe30755dea337e2263b56eb9d7e",
    "labels/annotator_B.csv": "bca88729bf88f0dc93edae036e13c096288332975ed2b8714f02d22c11f8ebbe",
    "labels/gold_adjudicated.csv": "c6e743dcbf817274cf98ae16d8a53845bcef013bafde4822c6d7eb3cab7020b9",
    "not_for_annotators/stratum_key_v1_0.csv": "05993bb7dd948af44ab741e44446aaa8759e33cb985c2174e41b445d9bc9d64a",
    "not_for_annotators/heldout_items_v1_0.jsonl": "fb47dbda801c85ead1890682454a2870d5e92ebb77749bca6a00cca3c32df35b",
}
OTHER = "other_work_random"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def same_work(row: dict) -> bool:
    return row["theme_work"] == row["passage_work"] and row["stratum"] != OTHER


def read_gold(p: Path) -> dict[str, str]:
    with p.open(encoding="utf-8-sig", newline="") as f:
        gold = {r["key"]: S.norm_label(r["final_label"]) for r in csv.DictReader(f)}
    if any(not v for v in gold.values()):
        raise SystemExit("gold has items without a final label")
    return gold


def subset(base: Path, out: Path, pins: dict[str, str] = PINS) -> dict:
    for rel, pin in pins.items():
        if sha(base / rel) != pin:
            raise SystemExit(f"{rel}: SHA-256 differs from the frozen file")
    key_rows = S.read_key(base / "not_for_annotators/stratum_key_v1_0.csv")
    keep = {r["key"] for r in key_rows if same_work(r)}
    keep_items = {r["item_id"] for r in key_rows if r["key"] in keep}
    if len(keep) != 120:
        raise SystemExit(f"expected 120 same-work items, found {len(keep)}")
    out.mkdir(parents=True, exist_ok=True)
    files = {}

    items = [json.loads(x) for x in (base / "not_for_annotators/heldout_items_v1_0.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    p = out / "heldout_items_samework_v1_1.jsonl"
    p.write_text("".join(json.dumps(i) + "\n" for i in items if i["item_id"] in keep_items), encoding="utf-8")
    files[p.name] = sha(p)

    p = out / "stratum_key_samework_v1_1.csv"
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(key_rows[0]))
        w.writeheader()
        w.writerows([r for r in key_rows if r["key"] in keep])
    files[p.name] = sha(p)

    gold = read_gold(base / "labels/gold_adjudicated.csv")
    p = out / "gold_adjudicated_samework_v1_1.csv"
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "final_label"])
        w.writerows([[k, gold[k]] for k in sorted(keep)])
    files[p.name] = sha(p)

    for who in "AB":
        labels = S.read_labels(base / f"labels/annotator_{who}.csv")
        p = out / f"annotator_{who}_samework_v1_1.csv"
        with p.open("w", encoding="utf-8", newline="") as f:   # the frozen scorer's offline-sheet format
            w = csv.writer(f)
            w.writerow(["sheet", "key", "label", "context_reason", "note"])
            w.writerows([[who, k, labels[k], "", ""] for k in sorted(keep)])
        files[p.name] = sha(p)

    rec = {"what": "P1A held-out amendment v1.1: 120 same-work items (AMENDMENT_v1_1.md)",
           "created_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
           "script_sha256": sha(Path(__file__)), "sources": {rel: pins[rel] for rel in pins}, "outputs": files,
           "n_items": len(keep)}
    (out / "samework_record_v1_1.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return rec


def factcg(gold_path: Path, key_path: Path, decisions: Path, out: Path) -> dict:
    gold = read_gold(gold_path)
    key_rows = S.read_key(key_path)
    with decisions.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    dec = {r["key"]: r["supported"].strip() == "1" for r in rows}
    if set(dec) != set(gold) or {r["key"] for r in key_rows} != set(gold):
        raise SystemExit("FactCG decisions, gold and key must cover the same 144 items")
    by = {r["key"]: r for r in key_rows}
    keys = sorted(gold)
    subsets = {"all": keys, "same_work_120": [k for k in keys if same_work(by[k])]}
    for s in ("retrieved", "same_work_random", OTHER):
        subsets[s] = [k for k in keys if by[k]["stratum"] == s]
    res: dict = {"what": "FactCG on all 144 held-out items (AMENDMENT_v1_1.md, 2.4)",
                 "created_utc": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
                 "inputs": {"gold": sha(gold_path), "key": sha(key_path), "decisions": sha(decisions)}}
    for name, ks in subsets.items():
        p2 = [(S.lvl1(gold[k]), "SUPPORTED" if dec[k] else "NOT_SUPPORTED") for k in ks if gold[k] != "CONTEXT_REQUIRED"]
        res[name] = {"n": len(ks), "precision_coverage": S.precision_block(dec, gold, ks), "level2_kappa": R.kappa(p2),
                     "level2_n": len(p2)}
    out.mkdir(parents=True, exist_ok=True)
    (out / "factcg_all144_v1_1.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    p = out / "factcg_decisions_samework_v1_1.csv"
    with p.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["key", "supported"])
        w.writerows([[k, int(dec[k])] for k in subsets["same_work_120"]])
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("subset")
    s.add_argument("--base", type=Path, default=BASE)
    s.add_argument("--out", type=Path, default=BASE / "samework")
    f = sub.add_parser("factcg")
    f.add_argument("--gold", type=Path, default=BASE / "labels/gold_adjudicated.csv")
    f.add_argument("--key", type=Path, default=BASE / "not_for_annotators/stratum_key_v1_0.csv")
    f.add_argument("--decisions", type=Path, required=True)
    f.add_argument("--out", type=Path, default=BASE / "samework")
    a = ap.parse_args(argv)
    if a.cmd == "subset":
        print(json.dumps(subset(a.base, a.out)["outputs"], indent=1))
    else:
        r = factcg(a.gold, a.key, a.decisions, a.out)
        print(json.dumps({k: r[k]["precision_coverage"] for k in ("all", "same_work_120", OTHER)}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
