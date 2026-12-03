#!/usr/bin/env python3
"""S1 final gate audit v0.3.2: replay strict checks and verify accepted answer accounting.

Does not change the original source-aware auditor, frozen retriever, or quotation
validator. Human philosophical support/speaker-stance review remains mandatory.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "inference"))
import s1_source_aware_phase1_audit_v0_1 as original_audit
import s1_source_aware_chat_v0_3_2 as gate
import s1_quality_retry_v0_3_2 as quality_retry
import s1_quote_retry_v0_2 as retry
import s1_response_quality_v0_3 as quality

VERSION = "S1_FINAL_GATE_AUDIT_V0_3_2"
ORIGINAL_AUDIT_SHA256 = "6cd78b9af22bfd08fd06fcd284ab978c6e25f3bef6f5e60f6808d730661c1ccd"


def hashfile(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_attempts(turn: dict, token_limit: int) -> list[str]:
    """Replay frozen citation checks plus separately versioned risk screen."""
    i = turn.get("turn_index")
    errors = []
    if turn.get("retrieval_status") != "MATCH":
        return [f"Turn {i}: final gate requires retrieved evidence"]
    attempts = turn.get("generation_attempts")
    if not isinstance(attempts, list) or not 1 <= len(attempts) <= 3:
        return [f"Turn {i}: invalid bounded attempt count"]
    if turn.get("quote_retry_policy") != retry.VERSION or turn.get("quality_guard_version") != quality.VERSION or turn.get("quality_retry_directive") != quality_retry.VERSION:
        errors.append(f"Turn {i}: unexpected policy version")
    quote_retries = sum(a.get("retry_reason") == "NONEXACT_QUOTE" for a in attempts)
    quality_retries = sum(a.get("retry_reason") == "QUALITY_RISK" for a in attempts)
    if (quote_retries > 1 or quality_retries > 1 or
        turn.get("quote_retry_count") != quote_retries or
        turn.get("quality_retry_count") != quality_retries):
        errors.append(f"Turn {i}: invalid retry counters")
    if attempts[0].get("retry_reason") != "ORIGINAL":
        errors.append(f"Turn {i}: initial attempt not original")
    hits = turn.get("retrieved_passages") or []
    previous = None
    for k, att in enumerate(attempts):
        raw = att.get("raw_model_answer")
        if not isinstance(raw, str):
            errors.append(f"Turn {i} attempt {k+1}: missing raw model answer")
            continue
        old_ok, old_refs, old_status = gate.v01.validate_generated(raw, hits)
        token_count = att.get("generated_tokens")
        reached = att.get("generation_reached_limit")
        if not isinstance(token_count,int) or not isinstance(reached,bool) or reached != (token_count >= token_limit):
            errors.append(f"Turn {i} attempt {k+1}: token-limit evidence mismatch")
        risk = quality.inspect(raw, hits, reached) if old_ok else []
        accepted = bool(old_ok) and not risk
        if (att.get("citation_accepted") != bool(old_ok) or
            att.get("quality_accepted") != (not risk if old_ok else False) or
            att.get("quality_risk_flags") != risk or
            att.get("quality_gate_status") != ("PASS_RISK_SCREEN_HUMAN_REVIEW_REQUIRED" if accepted else "BLOCKED") or
            att.get("accepted") != accepted or
            att.get("citation_validation") != old_status or
            att.get("verified_citation_indices") != (old_refs if old_ok else [])):
            errors.append(f"Turn {i} attempt {k+1}: failed validator/quality replay")
        hsh = att.get("actual_model_prompt_sha256")
        if not isinstance(hsh,str) or len(hsh) != 64:
            errors.append(f"Turn {i} attempt {k+1}: missing prompt hash")
        if previous is not None:
            if hsh == previous.get("actual_model_prompt_sha256"):
                errors.append(f"Turn {i}: corrective prompt did not change")
            reason = att.get("retry_reason")
            if reason == "NONEXACT_QUOTE":
                if (k != 1 or previous.get("citation_accepted") or
                    previous.get("citation_validation") != retry.NONEXACT_QUOTE_REASON):
                    errors.append(f"Turn {i}: quote retry not authorized")
            elif reason == "QUALITY_RISK":
                if (not previous.get("citation_accepted") or
                    not previous.get("quality_risk_flags") or k > 2):
                    errors.append(f"Turn {i}: quality retry not authorized")
            else:
                errors.append(f"Turn {i}: unknown retry transition")
        previous = att
    last = attempts[-1]
    for key in ('raw_model_answer','citation_validation','verified_citation_indices',
                'actual_model_prompt_sha256','generated_tokens','input_tokens','generation_reached_limit',
                'quality_gate_status','quality_risk_flags'):
        # A final rejected attempt may contain mechanically valid citations,
        # but must NOT expose those citations as verified for an accepted answer.
        expected = (last.get(key) if key != "verified_citation_indices" else
                    (last.get(key) if last.get("accepted") else []))
        if turn.get(key) != expected:
            errors.append(f"Turn {i}: selected {key} differs from final attempt")
    final = last.get("raw_model_answer") if last.get("accepted") else None
    if turn.get("accepted_answer") != final:
        errors.append(f"Turn {i}: rejected or modified answer was accepted")
    if final is None:
        errors.append(f"Turn {i}: no final citation-and-quality accepted answer")
    return errors


def audit(repo: Path, trace: Path, require_turns: int):
    if hashfile(repo/"src/evaluation/s1_source_aware_phase1_audit_v0_1.py") != ORIGINAL_AUDIT_SHA256:
        raise ValueError("Frozen original source-aware auditor bytes do not match evidence-package pin")
    pinned_cfg, _, _, _ = gate.checked_context(repo)  # validates frozen dependencies; no model loaded
    orig, reviews = original_audit.audit_trace(repo,trace)
    events = [json.loads(s) for s in trace.read_text(encoding="utf-8").splitlines() if s.strip()]
    headers=[e for e in events if e.get("event")=="s1_session_start"]
    turns=[e for e in events if e.get("event")=="turn"]
    problems=list(orig['problems'])
    if len(headers)!=1:
        problems.append("Expected exactly one start event")
    else:
        h=headers[0]
        if h.get("runtime_version") != gate.VERSION or h.get("schema_version") != gate.SCHEMA_COMPAT_VERSION:
            problems.append("Final-gate runtime/schema provenance mismatch")
        for k in ("max_new_tokens", "max_input_tokens", "do_sample", "seed", "model_id", "model_revision", "use_sft", "use_dapt"):
            if (h.get("configuration") or {}).get(k) != pinned_cfg.get(k):
                problems.append(f"Header model/decoding pin mismatch: {k}")
        if (h.get("response_quality_guard") != quality.VERSION or
            h.get("quality_retry_directive") != quality_retry.VERSION or
            h.get("max_generation_attempts_per_turn") != 3):
            problems.append("Response-quality guard provenance mismatch")
        if h.get("generation_retry_policy") != retry.VERSION:
            problems.append("Quote retry policy provenance mismatch")
        expected={"source_aware_chat_cli_sha256":hashfile(repo/"src/inference/s1_source_aware_chat_v0_3_2.py"),
                  "source_aware_original_cli_sha256":gate.ORIGINAL_CHAT_SHA256,
                  "quote_retry_code_sha256":hashfile(repo/"src/inference/s1_quote_retry_v0_2.py"),
                  "quality_guard_code_sha256":hashfile(repo/"src/inference/s1_response_quality_v0_3.py"),
                  "quality_retry_code_sha256":hashfile(repo/"src/inference/s1_quality_retry_v0_3_2.py"),
                  "v03_runtime_sha256":gate.PREVIOUS_GATE_V03_SHA256,
                  "v031_runtime_sha256":gate.PREVIOUS_GATE_V031_SHA256,
                  "previous_runtime_sha256":gate.PREVIOUS_CHAT_SHA256}
        for k,v in expected.items():
            if (h.get("hashes") or {}).get(k) != v:
                problems.append(f"Pinned runtime hash mismatch: {k}")
    if len(turns) != require_turns:
        problems.append(f"Expected {require_turns} conversation turns; found {len(turns)}")
    if [t.get("turn_index") for t in turns] != list(range(1,len(turns)+1)):
        problems.append("Non-sequential turn indices")
    limit = (headers[0].get("configuration") or {}).get("max_new_tokens") if len(headers)==1 else None
    if not isinstance(limit,int) or limit <= 0:
        problems.append("Missing pinned max_new_tokens in header")
        limit = 384
    for turn in turns:
        problems.extend(check_attempts(turn,limit))
    accepted=[t for t in turns if t.get('retrieval_status')=='MATCH' and
              isinstance(t.get('accepted_answer'),str) and t['accepted_answer'].strip() and
              t.get('quality_gate_status') == 'PASS_RISK_SCREEN_HUMAN_REVIEW_REQUIRED' and
              t.get('citation_validation') == 'PASS_MECHANICAL_CITATION_CHECKS_ONLY' and
              t.get('generation_reached_limit') is False]
    if len(accepted)!=len(turns):
        problems.append(f"Final gate needs cited answers for all {len(turns)} turns; accepted {len(accepted)}")
    report=dict(orig)
    report.update({"audit":VERSION,
                   "status":"BLOCKED" if problems else "PASS_MECHANICAL_HUMAN_REVIEW_PENDING",
                   "original_v0_1_auditor_matched_turn_count_not_acceptance":orig.get("accepted_cited_turns"),
                   "accepted_cited_turns":len(accepted),
                   "rejected_or_uncited_turns":len(turns)-len(accepted),
                   "require_turns":require_turns,
                   "quote_retry_total":sum(t.get('quote_retry_count',0) for t in turns),
                   "quality_retry_total":sum(t.get('quality_retry_count',0) for t in turns),
                   "attempt_counts":[len(t.get('generation_attempts',[])) for t in turns],
                   "problems":problems,
                   "limitations":["This is citation integrity plus a conservative response-risk screen, NOT semantic entailment certification.",
                                  "Review each cited philosophical claim, negation, speaker, speech act, and source alignment manually.",
                                  "Do not claim S1 freeze from this report alone."]})
    # Attach independently inspectable source and answer context to the human review queue.
    by_turn={t['turn_index']:t for t in turns}
    for r in reviews:
        t=by_turn.get(r.get('turn_index'))
        h=next((x for j,x in enumerate(t.get('retrieved_passages',[]),1) if f'[E{j}]'==r.get('marker')),None) if t else None
        r['question'] = t.get('user','') if t else ''
        r['accepted_answer_full'] = t.get('accepted_answer') or '' if t else ''
        r['exact_source_excerpt'] = h['excerpt'] if h else ''
        r['source_speaker_metadata'] = json.dumps(h['speaker'],ensure_ascii=False) if h else ''
        r['source_ends_with_question'] = 'YES' if h and h['excerpt'].rstrip().endswith('?') else 'NO' if h else ''
        r['reviewer_notes'] += (' Check whether an interrogative source has been transformed into an asserted conclusion.' if h and h['excerpt'].rstrip().endswith('?') else '')
    return report,reviews


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['audit-trace'])
    p.add_argument('--repo-root',default='.')
    p.add_argument('--trace-file',required=True)
    p.add_argument('--out-file',required=True)
    p.add_argument('--require-turns',type=int,default=2)
    a=p.parse_args()
    repo=Path(a.repo_root).expanduser().resolve()
    trace=Path(a.trace_file)
    if not trace.is_absolute():trace=repo/trace
    out=Path(a.out_file)
    if not out.is_absolute():out=repo/out
    csvpath=out.with_name(out.stem+'_human_review.csv')
    try:
        if a.require_turns<=0:raise ValueError('--require-turns must be positive')
        if out.exists() or csvpath.exists():raise FileExistsError('Audit output exists; use a fresh filename')
        if not trace.is_file():raise FileNotFoundError(trace)
        report, reviews=audit(repo,trace,a.require_turns)
        # Only publish once all inputs have been audited; never overwrite prior run evidence.
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False);f.write('\n')
        fields=['turn_index','marker','passage_id','work','question','accepted_answer_full',
                'exact_source_excerpt','source_speaker_metadata','source_ends_with_question',
                'claim_supported_YES_NO_QUALIFIED','speaker_attribution_YES_NO_UNCLEAR',
                'generated_quote_exact_YES_NO_UNCLEAR','reviewer_notes']
        with csvpath.open('x',encoding='utf-8',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(reviews)
        print(json.dumps({'status':report['status'], 'accepted_cited_turns':report['accepted_cited_turns'],
                          'turns_checked':report['turns_checked'], 'quote_retries':report['quote_retry_total'],
                          'quality_retries':report['quality_retry_total'],
                          'report':str(out),'human_review':str(csvpath), 'problems':report['problems']},indent=2))
        return 0 if not report['problems'] else 1
    except (OSError,ValueError,RuntimeError,ImportError) as exc:
        print(f'S1 FINAL GATE AUDIT BLOCKED: {type(exc).__name__}: {exc}',file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
