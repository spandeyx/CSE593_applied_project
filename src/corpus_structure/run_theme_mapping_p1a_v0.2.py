#!/usr/bin/env python3
from __future__ import annotations
import argparse, csv, json, re, time
from datetime import datetime, timezone
from pathlib import Path

ANNOTATOR_MODEL = "Qwen/Qwen3-4B-Instruct-2507"
ANNOTATOR_REVISION = "abcc171021d4f320b2e7f47c6f0deca67ded870c"

SYSTEM_PROMPT = """You are performing source-grounded thematic coding for an academic corpus.

You receive ONE token-bounded batch from ONE Platonic work. Identify only the strongest recurring
PHILOSOPHICAL themes in that batch.

STRICT RULES
1. Use ONLY the supplied passages. Do not use outside knowledge.
2. Return AT MOST FOUR themes. Fewer is better than weak themes.
3. A theme must be a substantive philosophical problem, value, concept, or line of inquiry recurring
   across at least TWO supplied passages.
4. Do NOT output merely a local accusation, legal/procedural event, biographical detail, character,
   plot detail, or one-off rhetorical move unless the passages clearly generalize it into a recurring
   philosophical problem.
5. Do NOT infer Socrates' final/global belief merely because an idea is discussed.
6. Preserve modality and alternatives. If the source presents possibilities, conditions, uncertainty,
   or unresolved alternatives, preserve that uncertainty rather than turning it into a doctrine.
7. Distinguish the Delphic oracle/oracle of Apollo from Socrates' daimonion/divine sign unless the
   supplied text explicitly identifies them.
8. Do not assign Socratic stance labels, B1-B5 labels, final theme IDs, or subthemes.
9. Cite only the 2-5 STRONGEST supporting passage IDs.
10. Keep the definition under 55 words and rationale under 55 words.
11. Return ONLY a valid JSON array. No markdown or commentary.

Each item must contain exactly:
{
  "candidate_theme_label": "concise neutral label",
  "candidate_definition": "source-grounded description preserving uncertainty",
  "supporting_passage_ids": ["exact passage id", "..."],
  "brief_evidence_rationale": "why the cited passages establish recurrence",
  "recurrence_strength": "HIGH" | "MEDIUM" | "LOW"
}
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
    p.add_argument("--max-new-tokens", type=int, default=1400)
    p.add_argument("--overwrite", action="store_true")
    return p.parse_args()

def read_jsonl(path):
    rows=[]
    with path.open(encoding="utf-8") as f:
        for n,line in enumerate(f,1):
            if line.strip():
                try: rows.append(json.loads(line))
                except json.JSONDecodeError as e:
                    raise RuntimeError(f"{path}:{n}: {e}") from e
    return rows

def write_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False)+"\n")

def extract_json_array(text):
    text=text.strip()
    text=re.sub(r"^```(?:json)?\s*","",text,flags=re.I)
    text=re.sub(r"\s*```$","",text)
    a,b=text.find("["),text.rfind("]")
    if a<0 or b<a: raise ValueError("No complete JSON array found")
    return json.loads(text[a:b+1])

def prompt_for(batch):
    parts=[f"WORK: {batch['work']}",f"BATCH_ID: {batch['batch_id']}","","PASSAGES:"]
    for p in batch["passages"]:
        parts.append(f"\n[{p['passage_id']}]\n{p['text']}")
    return "\n".join(parts)

def wc(x): return len(str(x).split())

def validate(cands,batch):
    allowed={p["passage_id"] for p in batch["passages"]}
    req={"candidate_theme_label","candidate_definition","supporting_passage_ids",
         "brief_evidence_rationale","recurrence_strength"}
    out=[]; issues=[]
    if not isinstance(cands,list): return [],["top-level output is not a list"]
    if len(cands)>4: issues.append(f"batch emitted {len(cands)} candidates; maximum is 4")
    for i,c in enumerate(cands,1):
        local=[]
        if not isinstance(c,dict):
            issues.append(f"candidate {i}: not an object"); continue
        missing=sorted(req-set(c)); extra=sorted(set(c)-req)
        if missing: local.append(f"missing fields: {missing}")
        if extra: local.append(f"unexpected fields: {extra}")
        sup=c.get("supporting_passage_ids",[])
        if not isinstance(sup,list):
            local.append("supporting_passage_ids is not a list"); sup=[]
        else:
            if len(sup)<2: local.append("fewer than 2 supporting passage IDs")
            if len(sup)>5: local.append("more than 5 supporting passage IDs")
            bad=sorted(set(sup)-allowed)
            if bad: local.append(f"cites passage IDs outside batch: {bad}")
            if len(set(sup))!=len(sup): local.append("duplicate supporting passage IDs")
        if c.get("recurrence_strength") not in {"HIGH","MEDIUM","LOW"}:
            local.append("invalid recurrence_strength")
        if wc(c.get("candidate_definition",""))>55:
            local.append("candidate_definition exceeds 55 words")
        if wc(c.get("brief_evidence_rationale",""))>55:
            local.append("brief_evidence_rationale exceeds 55 words")
        rec={"candidate_id":f"{batch['batch_id']}__theme_cand_v02_{i:02d}",
             "batch_id":batch["batch_id"],"source_id":batch["source_id"],"work":batch["work"],**c,
             "structural_validation":"STRUCTURALLY_VALID" if not local else "STRUCTURAL_ISSUES",
             "structural_issues":local,"review_status":"UNREVIEWED","review_notes":""}
        out.append(rec)
        issues.extend([f"{rec['candidate_id']}: {x}" for x in local])
    return out,issues

def main():
    args=parse_args()
    args.out_dir.mkdir(parents=True,exist_ok=True)
    args.results_dir.mkdir(parents=True,exist_ok=True)
    batches=read_jsonl(args.batches)
    if args.batch_id:
        wanted=set(args.batch_id); found={b["batch_id"] for b in batches}
        missing=sorted(wanted-found)
        if missing: raise RuntimeError(f"Requested batch IDs not found: {missing}")
        batches=[b for b in batches if b["batch_id"] in wanted]
    if args.limit is not None:
        batches=batches[:args.limit]
    if not batches: raise RuntimeError("No batches selected")

    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, __version__ as transformers_version
    if not torch.cuda.is_available(): raise RuntimeError("CUDA GPU required")

    tok=AutoTokenizer.from_pretrained(ANNOTATOR_MODEL,revision=ANNOTATOR_REVISION,use_fast=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(
        ANNOTATOR_MODEL,revision=ANNOTATOR_REVISION,dtype=torch.bfloat16,device_map={"":0},trust_remote_code=False
    )
    model.eval()

    allc=[]; raw=[]; summary=[]; started=time.time()
    with torch.inference_mode():
        for idx,b in enumerate(batches,1):
            messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":prompt_for(b)}]
            rendered=tok.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
            inputs=tok(rendered,return_tensors="pt",add_special_tokens=False).to(model.device)
            output=model.generate(**inputs,max_new_tokens=args.max_new_tokens,do_sample=False,use_cache=True,
                                  pad_token_id=tok.eos_token_id)
            gen=output[0,inputs["input_ids"].shape[1]:]
            n=int(gen.shape[0]); text=tok.decode(gen,skip_special_tokens=True).strip()
            hit=n>=args.max_new_tokens
            parse_ok=True; parse_error=""; cands=[]; issues=[]
            try:
                parsed=extract_json_array(text)
                cands,issues=validate(parsed,b)
            except Exception as e:
                parse_ok=False; parse_error=f"{type(e).__name__}: {e}"
            allc.extend(cands)
            raw.append({"batch_id":b["batch_id"],"source_id":b["source_id"],"work":b["work"],
                        "raw_model_output":text,"generated_token_count":n,"max_new_tokens":args.max_new_tokens,
                        "hit_generation_limit":hit,"parse_ok":parse_ok,"parse_error":parse_error})
            summary.append({"batch_id":b["batch_id"],"work":b["work"],"source_token_count":b["source_token_count"],
                            "generated_token_count":n,"hit_generation_limit":hit,"parse_ok":parse_ok,
                            "candidate_count":len(cands),"structural_issue_count":len(issues),"parse_error":parse_error})
            print(f"[{idx}/{len(batches)}] {b['batch_id']} gen_tokens={n} limit_hit={hit} "
                  f"parse_ok={parse_ok} candidates={len(cands)} issues={len(issues)}",flush=True)

    kind="smoke" if args.batch_id or args.limit is not None else "full"
    cp=args.out_dir/f"p1a_theme_candidates_v0.2_{kind}.jsonl"
    rp=args.out_dir/f"p1a_raw_outputs_v0.2_{kind}.jsonl"
    sp=args.results_dir/f"p1a_theme_mapping_summary_v0.2_{kind}.csv"
    mp=args.results_dir/f"p1a_theme_mapping_run_v0.2_{kind}.json"
    for p in (cp,rp,sp,mp):
        if p.exists() and not args.overwrite:
            raise FileExistsError(f"{p} already exists; use --overwrite only for intentional reruns")
    write_jsonl(cp,allc); write_jsonl(rp,raw)
    fields=["batch_id","work","source_token_count","generated_token_count","hit_generation_limit",
            "parse_ok","candidate_count","structural_issue_count","parse_error"]
    with sp.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(summary)
    meta={"generated_utc":datetime.now(timezone.utc).isoformat(),"version":"P1A_v0.2","run_kind":kind,
          "annotator_model":ANNOTATOR_MODEL,"annotator_revision":ANNOTATOR_REVISION,
          "transformers_version":transformers_version,"torch_version":torch.__version__,
          "gpu":torch.cuda.get_device_name(0),"generation":{"do_sample":False,"max_new_tokens":args.max_new_tokens},
          "policy_changes_from_v0.1":["maximum 4 themes per batch","subthemes deferred",
                                     "2-5 strongest citations only","forensic/biographical/procedural exclusions",
                                     "explicit modality preservation","oracle vs daimonion distinction",
                                     "truncation detection"],
          "batches_processed":len(batches),"candidates_emitted":len(allc),
          "parse_failures":sum(not r["parse_ok"] for r in summary),
          "generation_limit_hits":sum(bool(r["hit_generation_limit"]) for r in summary),
          "structural_issues":sum(r["structural_issue_count"] for r in summary),
          "runtime_seconds":round(time.time()-started,3),
          "interpretation":"Unreviewed candidate themes only; do not use for proposition extraction yet."}
    mp.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf-8")
    print("P1A v0.2 run complete.")
    print(f"Candidates: {cp}")
    print(f"Raw outputs: {rp}")
    print(f"Summary: {sp}")
    print(f"Run metadata: {mp}")

if __name__=="__main__":
    main()
