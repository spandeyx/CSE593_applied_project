#!/usr/bin/env python3
"""S2 v0.2 exact-span evidence CANDIDATE builder (no SFT targets).

Inputs: the frozen v0.1 SFT source plan, passed legacy-source preflight,
and the existing normalized primary sources. The source-plan SHA and each
TRAIN_EVIDENCE normalized-source SHA must agree with that preflight.

Outputs are new, immutable-by-policy candidate JSONL, a manifest, and an
UNREVIEWED structural sampling CSV. No trained/approved examples are made.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

VERSION = "S2_EXACT_SPAN_CANDIDATES_V0_2"
ROLE_COUNTS = {"TRAIN_EVIDENCE": 8, "SFT_HELDOUT_EVAL_SOURCE": 2,
               "CROSS_TRADITION_REFERENCE_ONLY": 3}
MODES = {"speaker_label", "narrative_manual"}
# Anchored speaker headers, but never assert that the parsed label is correct.
HEADER = re.compile(r"(?m)^[ \t]*(?P<label>[A-Z][A-Z .'-]{1,40}):[ \t]*")
PARAGRAPH = re.compile(r"(?s)\S.*?(?=\n[ \t]*\n|\Z)")


def digest(blob: bytes) -> str:
    return hashlib.sha256(blob).hexdigest()


def hextext(text: str) -> str:
    return digest(text.encode("utf-8"))


def locate(root: Path, path: Path) -> Path:
    return path if path.is_absolute() else root / path


def load_plan(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as h:
        reader = csv.DictReader(h)
        required = {"source_id", "author", "work", "tradition", "persona_sft_role", "extraction_mode"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Source-plan required fields missing")
        return list(reader)


def source_segments(text: str, mode: str, window: int = 3, stride: int = 2):
    """Return (start,end,metadata) using *unchanged* decoded source characters."""
    if mode == "speaker_label":
        heads = list(HEADER.finditer(text))
        spans = []
        for n, m in enumerate(heads):
            end = heads[n + 1].start() if n + 1 < len(heads) else len(text)
            label = m.group("label").strip()
            spans.append((m.start(), end, label))
        for n, (start, end, label) in enumerate(spans):
            if label not in {"SOCRATES", "SOCR."}:
                continue
            context_start = spans[max(0, n - 2)][0]
            yield (context_start, end, {
                "candidate_kind": "speaker_turn_context",
                "speaker_label_candidate": label,
                "socrates_turn_start_char": start,
                "socrates_turn_end_char_exclusive": end,
                "context_header_labels": [v[2] for v in spans[max(0, n - 2):n]],
                "speaker_identity_status": "UNVERIFIED",
                "speech_act_status": "UNVERIFIED",
            })
    elif mode == "narrative_manual":
        if window <= 0 or stride <= 0:
            raise ValueError("window and stride must be positive")
        spans = [(m.start(), m.end()) for m in PARAGRAPH.finditer(text)]
        for start_i in range(0, len(spans), stride):
            subset = spans[start_i:start_i + window]
            if not subset:
                break
            yield (subset[0][0], subset[-1][1], {
                "candidate_kind": "narrative_window",
                "paragraph_start": start_i,
                "paragraph_end_exclusive": start_i + len(subset),
                "speaker_identity_status": "UNVERIFIED",
                "speech_act_status": "UNVERIFIED",
            })
            if start_i + window >= len(spans):
                break
    else:
        raise ValueError(f"Unknown extraction mode: {mode}")


def select_spread(records: list[dict], per_work: int = 8) -> list[dict]:
    """Deterministic structural sampling; no claim of philosophical coverage."""
    if len(records) <= per_work:
        return records[:]
    ix = sorted(set(round(i * (len(records) - 1) / (per_work - 1))
                    for i in range(per_work)))
    return [records[i] for i in ix]


def build(root: Path, plan_path: Path, normalized: Path, preflight_path: Path,
          *, window: int = 3, stride: int = 2, per_work: int = 8):
    if per_work < 2:
        raise ValueError("per_work must be at least 2")
    plan_bytes = plan_path.read_bytes()
    plan = load_plan(plan_path)
    preflight_bytes = preflight_path.read_bytes()
    preflight = json.loads(preflight_bytes)
    if preflight.get("version") != "S2_LEGACY_SOURCE_PREFLIGHT_V0_1":
        raise ValueError("Unexpected preflight version")
    if preflight.get("status") != "PREFLIGHT_COMPLETE_NOT_TRAINING_APPROVAL" or preflight.get("blockers"):
        raise ValueError("Preflight not structurally clear")
    if preflight.get("source_plan_sha256") != digest(plan_bytes):
        raise ValueError("Preflight and source-plan SHA mismatch")
    if len(plan) != 13 or len({r["source_id"] for r in plan}) != len(plan):
        raise ValueError("Expected 13 distinct source-plan entries")
    roles = Counter(r["persona_sft_role"].strip() for r in plan)
    if dict(roles) != ROLE_COUNTS:
        raise ValueError(f"Unexpected SFT source roles: {dict(roles)}")
    pinned = {r["source_id"]: r for r in preflight["sources"]}
    if set(pinned) != {r["source_id"] for r in plan}:
        raise ValueError("Preflight-source identity mismatch")
    records = []
    summary = []
    samples = []
    for row in plan:
        sid = row["source_id"].strip()
        role = row["persona_sft_role"].strip()
        mode = row["extraction_mode"].strip()
        pin = pinned[sid]
        if role != pin["role"] or mode != pin["mode"]:
            raise ValueError(f"Preflight role/mode mismatch: {sid}")
        if role != "TRAIN_EVIDENCE":
            summary.append({"source_id": sid, "work": row["work"], "role": role,
                            "candidates": 0, "status": "EXCLUDED"})
            continue
        if mode not in MODES or pin.get("excluded_from_training_bank") is not False:
            raise ValueError(f"Invalid train evidence admission: {sid}")
        path = normalized / f"{sid}.txt"
        raw = path.read_bytes()
        file_sha = digest(raw)
        if file_sha != pin.get("normalized_source_sha256"):
            raise ValueError(f"Normalized source changed from preflight: {sid}")
        text = raw.decode("utf-8")
        work_records = []
        for i, (start, end, extra) in enumerate(source_segments(text, mode, window, stride), 1):
            if not 0 <= start < end <= len(text):
                raise AssertionError(f"Invalid source span: {sid} {start}:{end}")
            excerpt = text[start:end]
            record = {
                "candidate_id": f"{sid}__s2v02_{i:05d}",
                "source_id": sid, "work": row["work"], "tradition": row["tradition"],
                "persona_sft_role": role, "prior_dapt_role": row["prior_dapt_role"],
                "extraction_mode": mode,
                "source_text_sha256": file_sha,
                "source_start_char": start,
                "source_end_char_exclusive": end,
                "exact_source_excerpt": excerpt,
                "excerpt_sha256": hextext(excerpt),
                **extra,
                "review_status": "UNREVIEWED",
                "behavior_label_status": "UNREVIEWED",
                "primary_behavior": None,
                "training_target_created": False,
                "split": "UNASSIGNED",
                "family_id": None,
                "review_notes": "",
            }
            assert text[record["source_start_char"]:record["source_end_char_exclusive"]] == excerpt
            work_records.append(record)
        records.extend(work_records)
        summary.append({"source_id": sid, "work": row["work"], "role": role,
                        "candidates": len(work_records),
                        "status": "STRUCTURAL_CANDIDATES_UNREVIEWED"})
        for rec in select_spread(work_records, per_work=per_work):
            samples.append({"candidate_id": rec["candidate_id"], "work": rec["work"],
                            "kind": rec["candidate_kind"],
                            "start_char": rec["source_start_char"],
                            "end_char": rec["source_end_char_exclusive"],
                            "excerpt_sha256": rec["excerpt_sha256"],
                            "preview": rec["exact_source_excerpt"][:450].replace("\n", " "),
                            "speaker_identity_decision": "", "source_span_decision": "",
                            "reviewer_notes": ""})
    manifest = {
        "version": VERSION, "status": "CANDIDATES_ONLY_HUMAN_REVIEW_PENDING",
        "training_examples_created": 0, "approved_candidates": 0,
        "preflight_sha256": digest(preflight_bytes),
        "source_plan_sha256": digest(plan_bytes),
        "source_counts": dict(sorted(roles.items())),
        "source_summary": summary,
        "candidate_count": len(records), "review_sample_count": len(samples),
        "limits": [
            "Speaker headers and narrative windows are unverified structural candidates, not reviewed Socratic turns.",
            "Exact UTF-8-decoded source character offsets and SHA-256 are auditable; no source normalization applied.",
            "Overlapping source spans require future leakage-safe family/scene grouping; no train/development split assigned.",
            "No B1-B5 labels, human approvals, LLM-created targets, training, or independent test certification.",
            "SFT-heldout and cross-tradition works excluded; DAPT prior exposure and S1 development exposure still apply.",
        ],
    }
    return records, samples, manifest


def publish(records, samples, manifest, out_dir: Path) -> None:
    """Exclusive creation: prevalidate all paths before writing any output."""
    outputs = {
        "candidates": out_dir / "s2_evidence_candidates_v0_2.jsonl",
        "manifest": out_dir / "s2_evidence_candidates_manifest_v0_2.json",
        "sample": out_dir / "s2_structural_review_sample_v0_2.csv",
    }
    already = [str(p) for p in outputs.values() if p.exists()]
    if already:
        raise FileExistsError("Refusing to overwrite existing output(s): " + ", ".join(already))
    out_dir.mkdir(parents=True, exist_ok=True)
    with outputs["candidates"].open("x", encoding="utf-8") as h:
        for rec in records:
            h.write(json.dumps(rec, ensure_ascii=False, sort_keys=True) + "\n")
    with outputs["manifest"].open("x", encoding="utf-8") as h:
        json.dump(manifest, h, ensure_ascii=False, indent=2, sort_keys=True)
        h.write("\n")
    with outputs["sample"].open("x", encoding="utf-8", newline="") as h:
        fields = ["candidate_id", "work", "kind", "start_char", "end_char",
                  "excerpt_sha256", "preview", "speaker_identity_decision",
                  "source_span_decision", "reviewer_notes"]
        w = csv.DictWriter(h, fieldnames=fields)
        w.writeheader()
        w.writerows(samples)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=Path("."))
    ap.add_argument("--source-plan", type=Path, default=Path("docs/archive/persona_sft_v0.1/persona_sft_source_plan_v0.1.csv"))
    ap.add_argument("--normalized-dir", type=Path, default=Path("data/sources/normalized"))
    ap.add_argument("--preflight-file", type=Path,
                    default=Path("results/s2/readiness_v0_1/s2_legacy_source_preflight_v0_1.json"))
    ap.add_argument("--out-dir", type=Path, default=Path("results/s2/evidence_candidates_v0_2"))
    ap.add_argument("--narrative-window", type=int, default=3)
    ap.add_argument("--narrative-stride", type=int, default=2)
    ap.add_argument("--sample-per-work", type=int, default=8)
    args = ap.parse_args()
    root = args.repo_root.resolve()
    records, samples, manifest = build(root, locate(root,args.source_plan),locate(root,args.normalized_dir),
                                       locate(root,args.preflight_file), window=args.narrative_window,
                                       stride=args.narrative_stride,per_work=args.sample_per_work)
    publish(records,samples,manifest,locate(root,args.out_dir))
    print(json.dumps({"status": manifest["status"], "candidate_count": len(records),
                      "review_sample_count": len(samples),
                      "out_dir": str(locate(root,args.out_dir))}, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
