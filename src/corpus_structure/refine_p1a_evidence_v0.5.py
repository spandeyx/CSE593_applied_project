#!/usr/bin/env python3
"""
P1A v0.5 — evidence-only refinement for frozen v0.4 theme candidates.

Important:
- DOES NOT regenerate or rewrite candidate themes.
- Reads frozen v0.4 smoke candidates.
- For each candidate, evaluates evidence ONE THEME AT A TIME.
- Excludes deterministic assent-only / non-substantive standalone passages.
- Requires 2–4 exact local passage refs with support strength + concise reason.
- Maps local refs back to canonical passage IDs deterministically.
- Preserves original v0.4 candidate fields unchanged and writes a new v0.5 artifact.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

ANNOTATOR_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ANNOTATOR_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"

EVIDENCE_SYSTEM_PROMPT = """You are adjudicating source evidence for ONE already-frozen philosophical theme candidate.

The theme itself is NOT to be changed.

TASK
Select the 2–4 strongest passages that materially support the frozen theme.

RULES
1. Use ONLY the supplied eligible passages.
2. Do not create, rename, merge, reinterpret, or revise the theme.
3. Select only passages that materially instantiate the theme.
4. Mere topical proximity, shared vocabulary, narrative adjacency, or speaker assent is insufficient.
5. Prefer self-contained substantive passages.
6. Return between 2 and 4 exact local passage refs.
7. For every selected passage, give:
   - support_strength: STRONG or MODERATE
   - a concise reason <= 25 words explaining exactly how it supports the theme.
8. Never invent or shorten a passage reference.
9. Return ONLY valid compact JSON.

Output:
[
  {
    "passage_ref": "P003",
    "support_strength": "STRONG",
    "support_reason": "Directly frames wisdom as recognition of the limits of one's knowledge."
  }
]
"""

ASSENT_ONLY_PATTERNS = [
    r"^\s*yes[\s.!?]*$",
    r"^\s*no[\s.!?]*$",
    r"^\s*exactly[\s.!?]*$",
    r"^\s*certainly[\s.!?]*$",
    r"^\s*by all means[\s.!?]*$",
    r"^\s*very true[\s.!?]*$",
    r"^\s*true[\s.!?]*$",
    r"^\s*indeed[\s.!?]*$",
    r"^\s*of course[\s.!?]*$",
    r"^\s*i should very much like[\s.!?]*$",
    r"^\s*quite so[\s.!?]*$",
]

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--candidates",
        type=Path,
        default=Path(
            "data/corpus_structure/themes/candidates/"
            "p1a_theme_candidates_v0.4_smoke.jsonl"
        ),
    )
    p.add_argument(
        "--batches",
        type=Path,
        default=Path(
            "data/corpus_structure/themes/batches/"
            "theme_mapping_batches_v0.1.jsonl"
        ),
    )
    p.add_argument(
        "--out-dir",
        type=Path,
        default=Path("data/corpus_structure/themes/candidates"),
    )
    p.add_argument(
        "--results-dir",
        type=Path,
        default=Path("results/corpus_structure"),
    )
    p.add_argument("--candidate-id", action="append", default=[])
    p.add_argument("--max-new-tokens", type=int, default=500)
    p.add_argument("--overwrite", action="store_true")
    return p.parse_args()

def read_jsonl(path: Path):
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as e:
                raise RuntimeError(f"{path}:{line_no}: invalid JSON: {e}") from e
    return rows

def write_jsonl(path: Path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

def extract_json_array(text: str):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    start = text.find("[")
    end = text.rfind("]")
    if start < 0 or end < start:
        raise ValueError("No complete JSON array found")
    return json.loads(text[start:end + 1])

def is_assent_only(text: str) -> bool:
    cleaned = text.strip().lower()
    cleaned = re.sub(r"^[A-Z][A-Z .'-]{1,30}:\s*", "", text.strip()).strip().lower()
    return any(re.fullmatch(p, cleaned, flags=re.I) for p in ASSENT_ONLY_PATTERNS)

def is_eligible_passage(text: str) -> tuple[bool, str]:
    if is_assent_only(text):
        return False, "assent_only"
    words = re.findall(r"\b\w+\b", text)
    if len(words) < 6:
        return False, "too_short_for_standalone_evidence"
    return True, "eligible"

def build_evidence_prompt(candidate: dict, batch: dict):
    alias_to_full = {}
    excluded = []
    parts = [
        f"WORK: {candidate['work']}",
        f"CANDIDATE_ID: {candidate['candidate_id']}",
        f"FROZEN_THEME_LABEL: {candidate['candidate_theme_label']}",
        f"FROZEN_THEME_DEFINITION: {candidate['candidate_definition']}",
        "",
        "ELIGIBLE PASSAGES:",
    ]

    eligible_idx = 0
    for passage in batch["passages"]:
        ok, reason = is_eligible_passage(passage["text"])
        if not ok:
            excluded.append({
                "passage_id": passage["passage_id"],
                "reason": reason,
            })
            continue
        eligible_idx += 1
        alias = f"P{eligible_idx:03d}"
        alias_to_full[alias] = passage["passage_id"]
        parts.append(f"\n[{alias}]\n{passage['text']}")

    return "\n".join(parts), alias_to_full, excluded

def validate_evidence(rows, alias_to_full):
    issues = []
    cleaned = []

    if not isinstance(rows, list):
        return [], ["top-level evidence output is not a list"]

    if len(rows) < 2:
        issues.append("fewer than 2 selected evidence passages")
    if len(rows) > 4:
        issues.append("more than 4 selected evidence passages")

    seen = set()

    for i, row in enumerate(rows, 1):
        local = []
        if not isinstance(row, dict):
            issues.append(f"row {i}: not an object")
            continue

        expected = {"passage_ref", "support_strength", "support_reason"}
        missing = sorted(expected - set(row))
        extra = sorted(set(row) - expected)
        if missing:
            local.append(f"missing fields: {missing}")
        if extra:
            local.append(f"unexpected fields: {extra}")

        ref = row.get("passage_ref")
        strength = row.get("support_strength")
        reason = str(row.get("support_reason", ""))

        if ref not in alias_to_full:
            local.append(f"unknown passage_ref: {ref}")
        if ref in seen:
            local.append(f"duplicate passage_ref: {ref}")
        seen.add(ref)

        if strength not in {"STRONG", "MODERATE"}:
            local.append(f"invalid support_strength: {strength}")

        if len(reason.split()) > 25:
            local.append("support_reason exceeds 25 words")

        cleaned.append({
            "passage_ref": ref,
            "passage_id": alias_to_full.get(ref),
            "support_strength": strength,
            "support_reason": reason,
            "structural_issues": local,
        })
        issues.extend([f"row {i}: {x}" for x in local])

    return cleaned, issues

def main():
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.results_dir.mkdir(parents=True, exist_ok=True)

    candidates = read_jsonl(args.candidates)
    batches = {b["batch_id"]: b for b in read_jsonl(args.batches)}

    if args.candidate_id:
        wanted = set(args.candidate_id)
        available = {c["candidate_id"] for c in candidates}
        missing = sorted(wanted - available)
        if missing:
            raise RuntimeError(f"Requested candidate IDs not found: {missing}")
        candidates = [c for c in candidates if c["candidate_id"] in wanted]

    if not candidates:
        raise RuntimeError("No candidates selected")

    for c in candidates:
        if c["batch_id"] not in batches:
            raise RuntimeError(f"Missing batch for candidate: {c['candidate_id']}")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, __version__ as transformers_version

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required")

    tok = AutoTokenizer.from_pretrained(
        ANNOTATOR_MODEL,
        revision=ANNOTATOR_REVISION,
        use_fast=True,
        trust_remote_code=False,
    )
    model = AutoModelForCausalLM.from_pretrained(
        ANNOTATOR_MODEL,
        revision=ANNOTATOR_REVISION,
        dtype=torch.bfloat16,
        device_map={"": 0},
        trust_remote_code=False,
    )
    model.eval()

    refined = []
    raw_outputs = []
    summary = []
    started = time.time()

    with torch.inference_mode():
        for idx, candidate in enumerate(candidates, 1):
            batch = batches[candidate["batch_id"]]
            user_prompt, alias_to_full, excluded = build_evidence_prompt(candidate, batch)

            messages = [
                {"role": "system", "content": EVIDENCE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ]
            rendered = tok.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True
            )
            inputs = tok(
                rendered,
                return_tensors="pt",
                add_special_tokens=False,
            ).to(model.device)

            output = model.generate(
                **inputs,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
                use_cache=True,
                pad_token_id=tok.eos_token_id,
            )

            gen = output[0, inputs["input_ids"].shape[1]:]
            generated_tokens = int(gen.shape[0])
            raw_text = tok.decode(gen, skip_special_tokens=True).strip()
            limit_hit = generated_tokens >= args.max_new_tokens

            parse_ok = True
            parse_error = ""
            validated = []
            issues = []

            try:
                parsed = extract_json_array(raw_text)
                validated, issues = validate_evidence(parsed, alias_to_full)
            except Exception as e:
                parse_ok = False
                parse_error = f"{type(e).__name__}: {e}"

            valid_evidence = [
                e for e in validated
                if not e["structural_issues"] and e["passage_id"] is not None
            ]

            # Preserve all original v0.4 theme fields exactly.
            new_record = dict(candidate)
            new_record["evidence_refinement_version"] = "P1A_evidence_v0.5"
            new_record["evidence_refinement_status"] = (
                "STRUCTURALLY_VALID"
                if parse_ok and not limit_hit and not issues and 2 <= len(valid_evidence) <= 4
                else "STRUCTURAL_ISSUES"
            )
            new_record["v0_4_supporting_passage_refs"] = candidate.get(
                "supporting_passage_refs", []
            )
            new_record["v0_4_supporting_passage_ids"] = candidate.get(
                "supporting_passage_ids", []
            )
            new_record["v0_5_evidence"] = valid_evidence
            new_record["supporting_passage_refs"] = [
                e["passage_ref"] for e in valid_evidence
            ]
            new_record["supporting_passage_ids"] = [
                e["passage_id"] for e in valid_evidence
            ]
            new_record["evidence_selection_policy"] = (
                "one_theme_at_a_time_adjudication_with_deterministic_passage_eligibility"
            )
            new_record["evidence_refinement_issues"] = issues

            refined.append(new_record)

            raw_outputs.append({
                "candidate_id": candidate["candidate_id"],
                "batch_id": candidate["batch_id"],
                "work": candidate["work"],
                "excluded_passages": excluded,
                "eligible_passage_count": len(alias_to_full),
                "local_ref_map": alias_to_full,
                "raw_model_output": raw_text,
                "generated_token_count": generated_tokens,
                "max_new_tokens": args.max_new_tokens,
                "hit_generation_limit": limit_hit,
                "parse_ok": parse_ok,
                "parse_error": parse_error,
                "structural_issues": issues,
            })

            summary.append({
                "candidate_id": candidate["candidate_id"],
                "work": candidate["work"],
                "parse_ok": parse_ok,
                "hit_generation_limit": limit_hit,
                "eligible_passage_count": len(alias_to_full),
                "excluded_passage_count": len(excluded),
                "selected_evidence_count": len(valid_evidence),
                "structural_issue_count": len(issues),
                "parse_error": parse_error,
            })

            print(
                f"[{idx}/{len(candidates)}] {candidate['candidate_id']} "
                f"parse_ok={parse_ok} limit_hit={limit_hit} "
                f"selected={len(valid_evidence)} issues={len(issues)}",
                flush=True,
            )

    out_candidates = args.out_dir / "p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl"
    out_raw = args.out_dir / "p1a_evidence_raw_outputs_v0.5_smoke.jsonl"
    out_csv = args.results_dir / "p1a_evidence_refinement_summary_v0.5_smoke.csv"
    out_meta = args.results_dir / "p1a_evidence_refinement_run_v0.5_smoke.json"

    for p in (out_candidates, out_raw, out_csv, out_meta):
        if p.exists() and not args.overwrite:
            raise FileExistsError(
                f"{p} exists; use --overwrite only for an intentional rerun"
            )

    write_jsonl(out_candidates, refined)
    write_jsonl(out_raw, raw_outputs)

    fields = [
        "candidate_id", "work", "parse_ok", "hit_generation_limit",
        "eligible_passage_count", "excluded_passage_count",
        "selected_evidence_count", "structural_issue_count", "parse_error"
    ]
    with out_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(summary)

    meta = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "version": "P1A_evidence_v0.5",
        "scope": "evidence-only refinement; v0.4 theme candidates frozen",
        "input_candidates": str(args.candidates),
        "annotator_model": ANNOTATOR_MODEL,
        "annotator_revision": ANNOTATOR_REVISION,
        "transformers_version": transformers_version,
        "torch_version": torch.__version__,
        "gpu": torch.cuda.get_device_name(0),
        "generation": {
            "do_sample": False,
            "max_new_tokens": args.max_new_tokens,
        },
        "eligibility_policy": {
            "exclude_assent_only": True,
            "exclude_standalone_passages_under_6_words": True,
            "source_text_not_modified": True,
        },
        "candidates_processed": len(candidates),
        "parse_failures": sum(not r["parse_ok"] for r in summary),
        "generation_limit_hits": sum(bool(r["hit_generation_limit"]) for r in summary),
        "structural_issues": sum(r["structural_issue_count"] for r in summary),
        "candidates_with_invalid_selected_count": sum(
            not (2 <= r["selected_evidence_count"] <= 4)
            for r in summary
        ),
        "runtime_seconds": round(time.time() - started, 3),
        "interpretation": (
            "Evidence-only smoke refinement. Theme labels/definitions/rationales "
            "remain inherited unchanged from P1A v0.4. Human semantic audit required."
        ),
    }
    out_meta.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print("P1A v0.5 evidence refinement complete.")
    print(f"Refined candidates: {out_candidates}")
    print(f"Raw outputs: {out_raw}")
    print(f"Summary: {out_csv}")
    print(f"Run metadata: {out_meta}")

if __name__ == "__main__":
    main()
