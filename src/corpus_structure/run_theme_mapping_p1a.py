#!/usr/bin/env python3
from __future__ import annotations
import argparse, csv, json, re, time
from datetime import datetime, timezone
from pathlib import Path

ANNOTATOR_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ANNOTATOR_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"

SYSTEM_PROMPT = '''You are performing source-grounded thematic coding for an academic corpus.

Your task is to identify candidate recurring philosophical themes and subthemes in ONE batch
from ONE Platonic work.

Rules:
1. Use ONLY the supplied passages. Do not use outside knowledge of Plato or Socrates.
2. A theme is a substantive philosophical topic, problem, or recurring line of inquiry—not a
   frequent word, plot detail, character name, or generic conversational feature.
3. Prefer themes supported by at least two passages in the batch when possible.
4. Preserve distinctions between related but non-equivalent ideas.
5. Do not infer Socrates' final/global beliefs merely because a proposition is discussed.
6. Do not assign Socratic stance labels, B1–B5 behavior labels, or final cross-work theme IDs.
7. Candidate labels must be concise and descriptive.
8. Every supporting_passage_id must be copied exactly from the supplied batch.
9. Return ONLY a valid JSON array. No markdown, commentary, or code fences.

Each array item must have exactly:
{
  "candidate_theme_label": "short label",
  "candidate_definition": "source-grounded definition of what is recurring in this batch",
  "candidate_subthemes": [
    {
      "label": "short subtheme label",
      "definition": "brief source-grounded explanation",
      "supporting_passage_ids": ["..."]
    }
  ],
  "supporting_passage_ids": ["..."],
  "brief_evidence_rationale": "why these passages instantiate the theme without claiming more than they support",
  "recurrence_strength": "HIGH" | "MEDIUM" | "LOW"
}

If the batch does not contain a defensible recurring philosophical theme, return [].
'''

def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--batches", type=Path, default=Path("data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl"))
    p.add_argument("--out-dir", type=Path, default=Path("data/corpus_structure/themes/candidates"))
    p.add_argument("--results-dir", type=Path, default=Path("results/corpus_structure"))
    p.add_argument("--limit", type=int, default=None)
    p.add_argument("--batch-id", action="append", default=[])
    p.add_argument("--max-new-tokens", type=int, default=2200)
    p.add_argument("--overwrite", action="store_true")
    return p.parse_args()

def read_jsonl(path: Path):
    rows=[]
    with path.open("r", encoding="utf-8") as f:
        for ln,line in enumerate(f,1):
            if line.strip():
                try: rows.append(json.loads(line))
                except json.JSONDecodeError as e: raise RuntimeError(f"{path}:{ln}: invalid JSON: {e}") from e
    return rows

def write_jsonl(path: Path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows: f.write(json.dumps(row, ensure_ascii=False)+"\n")

def extract_json_array(text: str):
    text=text.strip()
    text=re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text=re.sub(r"\s*```$", "", text)
    start=text.find("["); end=text.rfind("]")
    if start<0 or end<start: raise ValueError("No JSON array found in model output")
    return json.loads(text[start:end+1])

def build_user_prompt(batch):
    lines=[f"WORK: {batch['work']}", f"BATCH_ID: {batch['batch_id']}", "", "PASSAGES:"]
    for p in batch["passages"]:
        lines.append(f"\n[{p['passage_id']}]\n{p['text']}")
    return "\n".join(lines)

def validate_candidates(candidates, batch):
    allowed={p["passage_id"] for p in batch["passages"]}
    required={"candidate_theme_label","candidate_definition","candidate_subthemes","supporting_passage_ids","brief_evidence_rationale","recurrence_strength"}
    strengths={"HIGH","MEDIUM","LOW"}
    issues=[]; cleaned=[]
    if not isinstance(candidates,list): return [],["top-level output is not a list"]
    for i,c in enumerate(candidates,1):
        ci=[]
        if not isinstance(c,dict): issues.append(f"candidate {i}: not an object"); continue
        missing=sorted(required-set(c))
        if missing: ci.append(f"missing fields: {missing}")
        support=c.get("supporting_passage_ids",[])
        if not isinstance(support,list): ci.append("supporting_passage_ids is not a list"); support=[]
        bad=sorted(set(support)-allowed)
        if bad: ci.append(f"cites passage IDs outside batch: {bad}")
        if c.get("recurrence_strength") not in strengths: ci.append("invalid recurrence_strength")
        subs=c.get("candidate_subthemes",[])
        if not isinstance(subs,list): ci.append("candidate_subthemes is not a list")
        else:
            for j,s in enumerate(subs,1):
                if not isinstance(s,dict): ci.append(f"subtheme {j}: not an object"); continue
                sub_ids=s.get("supporting_passage_ids",[])
                if not isinstance(sub_ids,list): ci.append(f"subtheme {j}: supporting_passage_ids is not a list"); continue
                bad=sorted(set(sub_ids)-allowed)
                if bad: ci.append(f"subtheme {j}: cites IDs outside batch: {bad}")
        rec={
            "candidate_id":f"{batch['batch_id']}__theme_cand_{i:03d}",
            "batch_id":batch["batch_id"],"source_id":batch["source_id"],"work":batch["work"],
            **c,
            "structural_validation":"STRUCTURALLY_VALID" if not ci else "STRUCTURAL_ISSUES",
            "structural_issues":ci,"review_status":"UNREVIEWED","review_notes":""
        }
        cleaned.append(rec); issues.extend([f"{rec['candidate_id']}: {x}" for x in ci])
    return cleaned,issues

def main():
    args=parse_args(); args.out_dir.mkdir(parents=True,exist_ok=True); args.results_dir.mkdir(parents=True,exist_ok=True)
    batches=read_jsonl(args.batches)
    if args.batch_id:
        wanted=set(args.batch_id); batches=[b for b in batches if b["batch_id"] in wanted]
        missing=sorted(wanted-{b["batch_id"] for b in batches})
        if missing: raise RuntimeError(f"Requested batch IDs not found: {missing}")
    if args.limit is not None:
        if args.limit<1: raise ValueError("--limit must be >= 1")
        batches=batches[:args.limit]
    if not batches: raise RuntimeError("No batches selected")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, __version__ as transformers_version
    if not torch.cuda.is_available(): raise RuntimeError("CUDA GPU required for P1A annotation run")
    tokenizer=AutoTokenizer.from_pretrained(ANNOTATOR_MODEL, revision=ANNOTATOR_REVISION, use_fast=True, trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(ANNOTATOR_MODEL, revision=ANNOTATOR_REVISION, torch_dtype=torch.bfloat16, device_map={"":0}, trust_remote_code=False)
    model.eval()

    all_candidates=[]; raw_outputs=[]; summary_rows=[]; t0=time.time()
    with torch.inference_mode():
        for idx,batch in enumerate(batches,1):
            messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":build_user_prompt(batch)}]
            rendered=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
            inputs=tokenizer(rendered,return_tensors="pt",add_special_tokens=False).to(model.device)
            out=model.generate(**inputs,max_new_tokens=args.max_new_tokens,do_sample=False,use_cache=True,pad_token_id=tokenizer.eos_token_id)
            generated=out[0,inputs["input_ids"].shape[1]:]
            raw_text=tokenizer.decode(generated,skip_special_tokens=True).strip()
            parse_ok=True; parse_error=""; candidates=[]; issues=[]
            try:
                parsed=extract_json_array(raw_text); candidates,issues=validate_candidates(parsed,batch)
            except Exception as e:
                parse_ok=False; parse_error=f"{type(e).__name__}: {e}"
            all_candidates.extend(candidates)
            raw_outputs.append({"batch_id":batch["batch_id"],"source_id":batch["source_id"],"work":batch["work"],"raw_model_output":raw_text,"parse_ok":parse_ok,"parse_error":parse_error})
            summary_rows.append({"batch_id":batch["batch_id"],"work":batch["work"],"source_token_count":batch["source_token_count"],"parse_ok":parse_ok,"candidate_count":len(candidates),"structural_issue_count":len(issues),"parse_error":parse_error})
            print(f"[{idx}/{len(batches)}] {batch['batch_id']} parse_ok={parse_ok} candidates={len(candidates)} issues={len(issues)}",flush=True)

    suffix="smoke" if args.limit is not None or args.batch_id else "full"
    cand_path=args.out_dir/f"p1a_theme_candidates_v0.1_{suffix}.jsonl"
    raw_path=args.out_dir/f"p1a_raw_outputs_v0.1_{suffix}.jsonl"
    for p in (cand_path,raw_path):
        if p.exists() and not args.overwrite: raise FileExistsError(f"{p} exists; use --overwrite only for an intentional rerun")
    write_jsonl(cand_path,all_candidates); write_jsonl(raw_path,raw_outputs)

    summary_path=args.results_dir/f"p1a_theme_mapping_summary_v0.1_{suffix}.csv"
    fields=["batch_id","work","source_token_count","parse_ok","candidate_count","structural_issue_count","parse_error"]
    with summary_path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(summary_rows)

    meta={
        "generated_utc":datetime.now(timezone.utc).isoformat(),"run_kind":suffix,
        "annotator_model":ANNOTATOR_MODEL,"annotator_revision":ANNOTATOR_REVISION,
        "transformers_version":transformers_version,"torch_version":torch.__version__,"gpu":torch.cuda.get_device_name(0),
        "generation":{"do_sample":False,"max_new_tokens":args.max_new_tokens},
        "batches_processed":len(batches),"candidates_emitted":len(all_candidates),
        "parse_failures":sum(not r["parse_ok"] for r in summary_rows),
        "structural_issues":sum(r["structural_issue_count"] for r in summary_rows),
        "runtime_seconds":round(time.time()-t0,3),
        "interpretation":"Unreviewed candidates only; do not use for proposition extraction before human audit and consolidation."
    }
    meta_path=args.results_dir/f"p1a_theme_mapping_run_v0.1_{suffix}.json"
    meta_path.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
    print("P1A run complete.")
    print(f"Candidates: {cand_path}")
    print(f"Raw outputs: {raw_path}")
    print(f"Summary: {summary_path}")
    print(f"Run metadata: {meta_path}")

if __name__=="__main__": main()
