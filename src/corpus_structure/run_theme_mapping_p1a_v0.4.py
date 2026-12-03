#!/usr/bin/env python3
"""
P1A v0.4 — two-pass within-batch philosophical theme candidate extraction.

Pass A: identify at most 3 neutral philosophical theme candidates, without citations.
Pass B: rank the strongest source passages for each candidate using compact local refs.

Why two passes?
v0.3 showed that theme wording improved, but the annotator repeatedly ignored the
2–4 citation-count constraint. Separating theme discovery from evidence ranking
keeps each generation task simpler and makes evidence selection deterministic.

All outputs remain UNREVIEWED CANDIDATES.
"""

from __future__ import annotations
import argparse, csv, json, re, time
from datetime import datetime, timezone
from pathlib import Path

ANNOTATOR_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ANNOTATOR_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"

THEME_SYSTEM_PROMPT = """You are performing source-grounded thematic coding for an academic corpus.

You receive ONE token-bounded batch from ONE Platonic work.

TASK
Identify at most THREE strongest recurring PHILOSOPHICAL themes in this batch.
Do NOT cite passages in this pass.

RULES
1. Use ONLY the supplied text. Do not use outside knowledge.
2. A theme must recur across multiple supplied passages.
3. A theme must be a philosophical question, problem, value, concept, or tension.
4. Use neutral noun-phrase labels.
5. Definitions must describe WHAT IS BEING EXAMINED, not state a participant's proposed answer as settled truth.
6. Exclude courtroom procedure, defense strategy, local accusations/rebuttals, biography, plot, proper names,
   and one-off rhetorical maneuvers unless they clearly generalize into a philosophical issue.
7. A useful test: if removing the courtroom/plot setting makes the candidate meaningless, reject it.
8. Do not infer Socrates' final/global belief merely because an idea is discussed.
9. Preserve uncertainty, conditions, and alternatives.
10. Do not assign Socratic stance, B1-B5 labels, subthemes, propositions, or final/global theme IDs.
11. Keep each definition <= 40 words and rationale <= 35 words.
12. Return ONLY valid compact JSON.

Output:
[
  {
    "candidate_theme_label": "neutral concise label",
    "candidate_definition": "question/problem-oriented definition",
    "brief_theme_rationale": "why this is recurring and philosophically substantive",
    "recurrence_strength": "HIGH" | "MEDIUM" | "LOW"
  }
]
"""

EVIDENCE_SYSTEM_PROMPT = """You are selecting source evidence for previously generated philosophical theme candidates.

You receive:
- the candidate themes;
- the same source batch, with compact local passage references such as P001.

TASK
For EACH candidate, rank the strongest supporting passages.

RULES
1. Use ONLY the supplied passages.
2. Return between 2 and 6 passage references per candidate, strongest first.
3. Every reference must exactly match a supplied local reference such as P003.
4. Select passages that materially instantiate the candidate theme, not merely mention the same word.
5. Do not create new themes or alter candidate wording.
6. Return ONLY valid compact JSON.

Output:
[
  {
    "candidate_index": 1,
    "ranked_supporting_passage_refs": ["P003", "P010", "P021"]
  }
]
"""

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--batches", type=Path,
                   default=Path("data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl"))
    p.add_argument("--out-dir", type=Path,
                   default=Path("data/corpus_structure/themes/candidates"))
    p.add_argument("--results-dir", type=Path,
                   default=Path("results/corpus_structure"))
    p.add_argument("--batch-id", action="append", default=[])
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--theme-max-new-tokens", type=int, default=900)
    p.add_argument("--evidence-max-new-tokens", type=int, default=700)
    p.add_argument("--selected-evidence-count", type=int, default=3)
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

def build_passage_prompt(batch):
    alias_to_full = {}
    parts = [f"WORK: {batch['work']}", f"BATCH_ID: {batch['batch_id']}", "", "PASSAGES:"]
    for i, passage in enumerate(batch["passages"], 1):
        alias = f"P{i:03d}"
        alias_to_full[alias] = passage["passage_id"]
        parts.append(f"\n[{alias}]\n{passage['text']}")
    return "\n".join(parts), alias_to_full

def wc(x):
    return len(str(x).split())

def generate_json(model, tok, system_prompt, user_prompt, max_new_tokens):
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    rendered = tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
    inputs = tok(rendered, return_tensors="pt", add_special_tokens=False).to(model.device)
    output = model.generate(
        **inputs,
        max_new_tokens=max_new_tokens,
        do_sample=False,
        use_cache=True,
        pad_token_id=tok.eos_token_id,
    )
    gen = output[0, inputs["input_ids"].shape[1]:]
    n = int(gen.shape[0])
    text = tok.decode(gen, skip_special_tokens=True).strip()
    return text, n, n >= max_new_tokens

def validate_themes(themes):
    required = {
        "candidate_theme_label", "candidate_definition",
        "brief_theme_rationale", "recurrence_strength"
    }
    issues = []
    if not isinstance(themes, list):
        return [], ["theme output is not a list"]
    if len(themes) > 3:
        issues.append(f"theme pass emitted {len(themes)} candidates; maximum is 3")

    cleaned = []
    for i, t in enumerate(themes, 1):
        local = []
        if not isinstance(t, dict):
            issues.append(f"theme {i}: not an object")
            continue
        missing = sorted(required - set(t))
        extra = sorted(set(t) - required)
        if missing:
            local.append(f"missing fields: {missing}")
        if extra:
            local.append(f"unexpected fields: {extra}")
        if t.get("recurrence_strength") not in {"HIGH","MEDIUM","LOW"}:
            local.append("invalid recurrence_strength")
        if wc(t.get("candidate_definition","")) > 40:
            local.append("candidate_definition exceeds 40 words")
        if wc(t.get("brief_theme_rationale","")) > 35:
            local.append("brief_theme_rationale exceeds 35 words")
        cleaned.append(t)
        issues.extend([f"theme {i}: {x}" for x in local])
    return cleaned, issues

def validate_evidence(evidence_rows, n_candidates, alias_to_full, selected_n):
    by_index = {}
    issues = []

    if not isinstance(evidence_rows, list):
        return {}, ["evidence output is not a list"]

    for row in evidence_rows:
        if not isinstance(row, dict):
            issues.append("evidence row is not an object")
            continue
        idx = row.get("candidate_index")
        refs = row.get("ranked_supporting_passage_refs")
        if not isinstance(idx, int) or not (1 <= idx <= n_candidates):
            issues.append(f"invalid candidate_index: {idx}")
            continue
        if idx in by_index:
            issues.append(f"duplicate evidence row for candidate_index {idx}")
            continue
        if not isinstance(refs, list):
            issues.append(f"candidate {idx}: refs is not a list")
            refs = []
        if len(refs) < 2:
            issues.append(f"candidate {idx}: fewer than 2 ranked refs")
        if len(refs) > 6:
            issues.append(f"candidate {idx}: more than 6 ranked refs")
        if len(set(refs)) != len(refs):
            issues.append(f"candidate {idx}: duplicate refs")

        unknown = [r for r in refs if r not in alias_to_full]
        if unknown:
            issues.append(f"candidate {idx}: unknown refs {unknown}")

        valid_ranked = [r for r in refs if r in alias_to_full]
        # Deterministic policy: take the top N valid refs in the model's ranking.
        selected_refs = valid_ranked[:selected_n]
        if len(selected_refs) < 2:
            issues.append(f"candidate {idx}: fewer than 2 valid refs after validation")

        by_index[idx] = {
            "raw_ranked_refs": refs,
            "selected_refs": selected_refs,
            "selection_policy": f"top_{selected_n}_valid_ranked_refs",
        }

    for idx in range(1, n_candidates + 1):
        if idx not in by_index:
            issues.append(f"missing evidence row for candidate_index {idx}")

    return by_index, issues

def main():
    args = parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    args.results_dir.mkdir(parents=True, exist_ok=True)

    if args.selected_evidence_count < 2 or args.selected_evidence_count > 4:
        raise ValueError("--selected-evidence-count must be between 2 and 4")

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
        dtype=torch.bfloat16, device_map={"": 0}, trust_remote_code=False
    )
    model.eval()

    candidates_out, raw_out, summary = [], [], []
    started = time.time()

    with torch.inference_mode():
        for batch_i, batch in enumerate(batches, 1):
            passage_prompt, alias_to_full = build_passage_prompt(batch)

            theme_text, theme_tokens, theme_limit = generate_json(
                model, tok, THEME_SYSTEM_PROMPT, passage_prompt, args.theme_max_new_tokens
            )
            theme_parse_ok = True
            theme_parse_error = ""
            theme_issues = []
            themes = []
            try:
                parsed = extract_json_array(theme_text)
                themes, theme_issues = validate_themes(parsed)
            except Exception as e:
                theme_parse_ok = False
                theme_parse_error = f"{type(e).__name__}: {e}"

            evidence_parse_ok = False
            evidence_parse_error = ""
            evidence_tokens = 0
            evidence_limit = False
            evidence_text = ""
            evidence_issues = []
            evidence_map = {}

            if theme_parse_ok and themes:
                candidate_block = json.dumps(
                    [
                        {
                            "candidate_index": i,
                            "candidate_theme_label": t["candidate_theme_label"],
                            "candidate_definition": t["candidate_definition"],
                        }
                        for i, t in enumerate(themes, 1)
                    ],
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
                evidence_user_prompt = (
                    f"WORK: {batch['work']}\n"
                    f"BATCH_ID: {batch['batch_id']}\n\n"
                    f"CANDIDATES:\n{candidate_block}\n\n"
                    f"{passage_prompt.split('PASSAGES:',1)[1].join(['PASSAGES:', ''])}"
                )
                evidence_text, evidence_tokens, evidence_limit = generate_json(
                    model, tok, EVIDENCE_SYSTEM_PROMPT, evidence_user_prompt,
                    args.evidence_max_new_tokens
                )
                evidence_parse_ok = True
                try:
                    parsed_evidence = extract_json_array(evidence_text)
                    evidence_map, evidence_issues = validate_evidence(
                        parsed_evidence, len(themes), alias_to_full,
                        args.selected_evidence_count
                    )
                except Exception as e:
                    evidence_parse_ok = False
                    evidence_parse_error = f"{type(e).__name__}: {e}"

            records = []
            if theme_parse_ok and evidence_parse_ok:
                for idx, theme in enumerate(themes, 1):
                    ev = evidence_map.get(idx, {})
                    selected_refs = ev.get("selected_refs", [])
                    full_ids = [alias_to_full[r] for r in selected_refs]
                    local_issues = []
                    records.append({
                        "candidate_id": f"{batch['batch_id']}__theme_cand_v04_{idx:02d}",
                        "batch_id": batch["batch_id"],
                        "source_id": batch["source_id"],
                        "work": batch["work"],
                        "candidate_theme_label": theme["candidate_theme_label"],
                        "candidate_definition": theme["candidate_definition"],
                        "brief_theme_rationale": theme["brief_theme_rationale"],
                        "recurrence_strength": theme["recurrence_strength"],
                        "evidence_ranking_raw": ev.get("raw_ranked_refs", []),
                        "supporting_passage_refs": selected_refs,
                        "supporting_passage_ids": full_ids,
                        "evidence_selection_policy": ev.get("selection_policy", ""),
                        "structural_validation": "STRUCTURALLY_VALID",
                        "structural_issues": local_issues,
                        "review_status": "UNREVIEWED",
                        "review_notes": "",
                    })
                candidates_out.extend(records)

            total_issues = theme_issues + evidence_issues
            raw_out.append({
                "batch_id": batch["batch_id"],
                "source_id": batch["source_id"],
                "work": batch["work"],
                "local_ref_map": alias_to_full,
                "theme_raw_output": theme_text,
                "theme_generated_tokens": theme_tokens,
                "theme_limit_hit": theme_limit,
                "theme_parse_ok": theme_parse_ok,
                "theme_parse_error": theme_parse_error,
                "evidence_raw_output": evidence_text,
                "evidence_generated_tokens": evidence_tokens,
                "evidence_limit_hit": evidence_limit,
                "evidence_parse_ok": evidence_parse_ok,
                "evidence_parse_error": evidence_parse_error,
                "issues": total_issues,
            })
            summary.append({
                "batch_id": batch["batch_id"],
                "work": batch["work"],
                "theme_parse_ok": theme_parse_ok,
                "theme_limit_hit": theme_limit,
                "evidence_parse_ok": evidence_parse_ok,
                "evidence_limit_hit": evidence_limit,
                "candidate_count": len(records),
                "structural_issue_count": len(total_issues),
                "theme_parse_error": theme_parse_error,
                "evidence_parse_error": evidence_parse_error,
            })

            print(
                f"[{batch_i}/{len(batches)}] {batch['batch_id']} "
                f"theme_ok={theme_parse_ok} theme_limit={theme_limit} "
                f"evidence_ok={evidence_parse_ok} evidence_limit={evidence_limit} "
                f"candidates={len(records)} issues={len(total_issues)}",
                flush=True,
            )

    kind = "smoke" if args.batch_id or args.limit is not None else "full"
    candidates_path = args.out_dir / f"p1a_theme_candidates_v0.4_{kind}.jsonl"
    raw_path = args.out_dir / f"p1a_raw_outputs_v0.4_{kind}.jsonl"
    summary_path = args.results_dir / f"p1a_theme_mapping_summary_v0.4_{kind}.csv"
    meta_path = args.results_dir / f"p1a_theme_mapping_run_v0.4_{kind}.json"

    for p in (candidates_path, raw_path, summary_path, meta_path):
        if p.exists() and not args.overwrite:
            raise FileExistsError(f"{p} exists; use --overwrite only for intentional reruns")

    write_jsonl(candidates_path, candidates_out)
    write_jsonl(raw_path, raw_out)

    fields = [
        "batch_id","work","theme_parse_ok","theme_limit_hit",
        "evidence_parse_ok","evidence_limit_hit","candidate_count",
        "structural_issue_count","theme_parse_error","evidence_parse_error"
    ]
    with summary_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(summary)

    meta = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "version": "P1A_v0.4",
        "run_kind": kind,
        "annotator_model": ANNOTATOR_MODEL,
        "annotator_revision": ANNOTATOR_REVISION,
        "transformers_version": transformers_version,
        "torch_version": torch.__version__,
        "gpu": torch.cuda.get_device_name(0),
        "design": "two_pass_theme_then_evidence_ranking",
        "generation": {
            "do_sample": False,
            "theme_max_new_tokens": args.theme_max_new_tokens,
            "evidence_max_new_tokens": args.evidence_max_new_tokens,
            "selected_evidence_count": args.selected_evidence_count,
        },
        "changes_from_v0.3": [
            "theme discovery and evidence selection separated",
            "evidence refs ranked in a second pass",
            "top-N valid ranked evidence selected deterministically",
            "raw ranking preserved for audit",
        ],
        "batches_processed": len(batches),
        "candidates_emitted": len(candidates_out),
        "theme_parse_failures": sum(not r["theme_parse_ok"] for r in summary),
        "theme_generation_limit_hits": sum(bool(r["theme_limit_hit"]) for r in summary),
        "evidence_parse_failures": sum(not r["evidence_parse_ok"] for r in summary),
        "evidence_generation_limit_hits": sum(bool(r["evidence_limit_hit"]) for r in summary),
        "structural_issues": sum(r["structural_issue_count"] for r in summary),
        "runtime_seconds": round(time.time()-started, 3),
        "interpretation": "Unreviewed candidate themes only. Human semantic audit required before consolidation."
    }
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")

    print("P1A v0.4 run complete.")
    print(f"Candidates: {candidates_path}")
    print(f"Raw outputs: {raw_path}")
    print(f"Summary: {summary_path}")
    print(f"Run metadata: {meta_path}")

if __name__ == "__main__":
    main()
