#!/usr/bin/env python3
from __future__ import annotations
import argparse, csv, json, re, time
from datetime import datetime, timezone
from pathlib import Path

ANNOTATOR_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ANNOTATOR_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"

SYSTEM_PROMPT = r"""You are performing source-grounded thematic coding for an academic corpus.

You receive ONE token-bounded batch from ONE Platonic work. Identify only the strongest recurring PHILOSOPHICAL themes in that batch.

STRICT RULES
1. Use ONLY the supplied passages. Do not use outside knowledge.
2. Return AT MOST THREE themes. Fewer is better than weak themes. Return [] if no defensible recurring philosophical theme exists.
3. A theme must be a substantive philosophical QUESTION, PROBLEM, VALUE, CONCEPT, or TENSION recurring across at least TWO supplied passages.
4. Theme labels must be neutral noun phrases. Theme definitions must describe WHAT IS BEING EXAMINED. Do not state one speaker's proposed answer as established truth.
5. Exclude material that is primarily courtroom procedure, legal defense strategy, a local accusation/rebuttal, biography, plot, character naming, or a one-off rhetorical inconsistency unless it clearly generalizes into a recurring philosophical issue.
6. Do not infer Socrates' final/global belief merely because an idea is discussed.
7. Preserve uncertainty, conditionals, and alternatives. Never turn may/perhaps/if/an explored alternative into settled doctrine.
8. Distinguish the Delphic oracle/oracle of Apollo from Socrates' daimonion/divine sign unless the supplied text explicitly identifies them.
9. Do NOT assign Socratic stance, B1-B5 behavior labels, subthemes, or final/global theme IDs.
10. Cite only the 2-4 STRONGEST local passage references supplied below (for example P003). Never invent or shorten a reference.
11. Keep each definition <= 40 words and each rationale <= 35 words.
12. Return ONLY a compact valid JSON array. No markdown, code fences, or commentary.

Each item must contain exactly:
{
  "candidate_theme_label": "neutral concise label",
  "candidate_definition": "question/problem-oriented definition",
  "supporting_passage_refs": ["P001", "P007"],
  "brief_evidence_rationale": "why these cited passages establish recurrence",
  "recurrence_strength": "HIGH" | "MEDIUM" | "LOW"
}
"""

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--batches", type=Path, default=Path("data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl"))
    p.add_argument("--out-dir", type=Path, default=Path("data/corpus_structure/themes/candidates"))
    p.add_argument("--results-dir", type=Path, default=Path("results/corpus_structure"))
    p.add_argument("--batch-id", action="append", default=[])
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--max-new-tokens", type=int, default=1300)
    p.add_argument("--overwrite", action="store_true")
    return p.parse_args()

def read_jsonl(path):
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

def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")

def extract_json_array(text):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end < start:
        raise ValueError("No complete JSON array found")
    return json.loads(text[start:end+1])

def build_prompt(batch):
    alias_to_full = {}
    parts = [f"WORK: {batch['work']}", f"BATCH_ID: {batch['batch_id']}", "", "PASSAGES:"]
    for i, passage in enumerate(batch["passages"], start=1):
        alias = f"P{i:03d}"
        alias_to_full[alias] = passage["passage_id"]
        parts.append(f"\n[{alias}]\n{passage['text']}")
    return "\n".join(parts), alias_to_full

def wc(x):
    return len(str(x).split())

def validate_and_canonicalize(candidates, batch, alias_to_full):
    required = {
        "candidate_theme_label", "candidate_definition", "supporting_passage_refs",
        "brief_evidence_rationale", "recurrence_strength"
    }
    records, issues = [], []
    if not isinstance(candidates, list):
        return [], ["top-level output is not a list"]
    if len(candidates) > 3:
        issues.append(f"batch emitted {len(candidates)} candidates; maximum is 3")

    for i, c in enumerate(candidates, 1):
        local = []
        if not isinstance(c, dict):
            issues.append(f"candidate {i}: not an object")
            continue

        missing = sorted(required - set(c))
        extra = sorted(set(c) - required)
        if missing:
            local.append(f"missing fields: {missing}")
        if extra:
            local.append(f"unexpected fields: {extra}")

        refs = c.get("supporting_passage_refs", [])
        if not isinstance(refs, list):
            local.append("supporting_passage_refs is not a list")
            refs = []
        else:
            if len(refs) < 2:
                local.append("fewer than 2 supporting passage refs")
            if len(refs) > 4:
                local.append("more than 4 supporting passage refs")
            if len(set(refs)) != len(refs):
                local.append("duplicate supporting passage refs")
            bad = sorted(set(refs) - set(alias_to_full))
            if bad:
                local.append(f"unknown local passage refs: {bad}")

        if c.get("recurrence_strength") not in {"HIGH","MEDIUM","LOW"}:
            local.append("invalid recurrence_strength")
        if wc(c.get("candidate_definition","")) > 40:
            local.append("candidate_definition exceeds 40 words")
        if wc(c.get("brief_evidence_rationale","")) > 35:
            local.append("brief_evidence_rationale exceeds 35 words")

        full_ids = [alias_to_full[r] for r in refs if r in alias_to_full]
        rec = {
            "candidate_id": f"{batch['batch_id']}__theme_cand_v03_{i:02d}",
            "batch_id": batch["batch_id"],
            "source_id": batch["source_id"],
            "work": batch["work"],
            "candidate_theme_label": c.get("candidate_theme_label",""),
            "candidate_definition": c.get("candidate_definition",""),
            "supporting_passage_refs": refs,
            "supporting_passage_ids": full_ids,
            "brief_evidence_rationale": c.get("brief_evidence_rationale",""),
            "recurrence_strength": c.get("recurrence_strength",""),
            "structural_validation": "STRUCTURALLY_VALID" if not local else "STRUCTURAL_ISSUES",
            "structural_issues": local,
            "review_status": "UNREVIEWED",
            "review_notes": ""
        }
        records.append(rec)
        issues.extend([f"{rec['candidate_id']}: {x}" for x in local])
    return records, issues

def main():
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.results_dir.mkdir(parents=True, exist_ok=True)
    batches = read_jsonl(args.batches)

    if args.batch_id:
        wanted = set(args.batch_id)
        available = {b["batch_id"] for b in batches}
        missing = sorted(wanted - available)
        if missing:
            raise RuntimeError(f"Requested batch IDs not found: {missing}")
        batches = [b for b in batches if b["batch_id"] in wanted]
    if args.limit is not None:
        batches = batches[:args.limit]
    if not batches:
        raise RuntimeError("No batches selected")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, __version__ as transformers_version

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required")

    tok = AutoTokenizer.from_pretrained(
        ANNOTATOR_MODEL, revision=ANNOTATOR_REVISION, use_fast=True, trust_remote_code=False
    )
    model = AutoModelForCausalLM.from_pretrained(
        ANNOTATOR_MODEL, revision=ANNOTATOR_REVISION,
        dtype=torch.bfloat16, device_map={"":0}, trust_remote_code=False
    )
    model.eval()

    all_candidates, raw_outputs, summary_rows = [], [], []
    started = time.time()

    with torch.inference_mode():
        for idx, batch in enumerate(batches, 1):
            user_prompt, alias_to_full = build_prompt(batch)
            messages = [
                {"role":"system","content":SYSTEM_PROMPT},
                {"role":"user","content":user_prompt}
            ]
            rendered = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
            inputs = tok(rendered, return_tensors="pt", add_special_tokens=False).to(model.device)

            output = model.generate(
                **inputs,
                max_new_tokens=args.max_new_tokens,
                do_sample=False,
                use_cache=True,
                pad_token_id=tok.eos_token_id
            )
            gen = output[0, inputs["input_ids"].shape[1]:]
            n = int(gen.shape[0])
            text = tok.decode(gen, skip_special_tokens=True).strip()
            limit_hit = n >= args.max_new_tokens

            parse_ok = True
            parse_error = ""
            records, issues = [], []
            try:
                parsed = extract_json_array(text)
                records, issues = validate_and_canonicalize(parsed, batch, alias_to_full)
            except Exception as e:
                parse_ok = False
                parse_error = f"{type(e).__name__}: {e}"

            all_candidates.extend(records)
            raw_outputs.append({
                "batch_id": batch["batch_id"],
                "source_id": batch["source_id"],
                "work": batch["work"],
                "local_ref_map": alias_to_full,
                "raw_model_output": text,
                "generated_token_count": n,
                "max_new_tokens": args.max_new_tokens,
                "hit_generation_limit": limit_hit,
                "parse_ok": parse_ok,
                "parse_error": parse_error
            })
            summary_rows.append({
                "batch_id": batch["batch_id"],
                "work": batch["work"],
                "source_token_count": batch["source_token_count"],
                "generated_token_count": n,
                "hit_generation_limit": limit_hit,
                "parse_ok": parse_ok,
                "candidate_count": len(records),
                "structural_issue_count": len(issues),
                "parse_error": parse_error
            })
            print(
                f"[{idx}/{len(batches)}] {batch['batch_id']} "
                f"gen_tokens={n} limit_hit={limit_hit} parse_ok={parse_ok} "
                f"candidates={len(records)} issues={len(issues)}",
                flush=True
            )

    kind = "smoke" if args.batch_id or args.limit is not None else "full"
    candidates_path = args.out_dir / f"p1a_theme_candidates_v0.3_{kind}.jsonl"
    raw_path = args.out_dir / f"p1a_raw_outputs_v0.3_{kind}.jsonl"
    summary_path = args.results_dir / f"p1a_theme_mapping_summary_v0.3_{kind}.csv"
    meta_path = args.results_dir / f"p1a_theme_mapping_run_v0.3_{kind}.json"

    for p in (candidates_path, raw_path, summary_path, meta_path):
        if p.exists() and not args.overwrite:
            raise FileExistsError(f"{p} exists; use --overwrite only for an intentional rerun")

    write_jsonl(candidates_path, all_candidates)
    write_jsonl(raw_path, raw_outputs)

    fields = [
        "batch_id","work","source_token_count","generated_token_count",
        "hit_generation_limit","parse_ok","candidate_count",
        "structural_issue_count","parse_error"
    ]
    with summary_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(summary_rows)

    meta = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "version": "P1A_v0.3",
        "run_kind": kind,
        "annotator_model": ANNOTATOR_MODEL,
        "annotator_revision": ANNOTATOR_REVISION,
        "transformers_version": transformers_version,
        "torch_version": torch.__version__,
        "gpu": torch.cuda.get_device_name(0),
        "generation": {"do_sample": False, "max_new_tokens": args.max_new_tokens},
        "changes_from_v0.2": [
            "local compact passage references mapped deterministically to canonical IDs",
            "maximum 3 themes per batch",
            "theme definitions must be inquiry/problem oriented",
            "2-4 strongest evidence passages only",
            "definition <=40 words; rationale <=35 words",
            "stronger exclusion of forensic/procedural/biographical material"
        ],
        "batches_processed": len(batches),
        "candidates_emitted": len(all_candidates),
        "parse_failures": sum(not r["parse_ok"] for r in summary_rows),
        "generation_limit_hits": sum(bool(r["hit_generation_limit"]) for r in summary_rows),
        "structural_issues": sum(r["structural_issue_count"] for r in summary_rows),
        "runtime_seconds": round(time.time()-started, 3),
        "interpretation": "Unreviewed candidate themes only. Do not use for proposition extraction before human audit and consolidation."
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print("P1A v0.3 run complete.")
    print(f"Candidates: {candidates_path}")
    print(f"Raw outputs: {raw_path}")
    print(f"Summary: {summary_path}")
    print(f"Run metadata: {meta_path}")

if __name__ == "__main__":
    main()
