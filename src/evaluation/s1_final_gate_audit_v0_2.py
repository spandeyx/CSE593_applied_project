#!/usr/bin/env python3
"""S1 final gate audit v0.2: original retrieval replay + accurate accepted-answer counts.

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
import s1_source_aware_chat_v0_2 as gate
import s1_quote_retry_v0_2 as retry

VERSION = "S1_FINAL_GATE_AUDIT_V0_2"
ORIGINAL_AUDIT_SHA256 = "6cd78b9af22bfd08fd06fcd284ab978c6e25f3bef6f5e60f6808d730661c1ccd"


def hashfile(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_attempts(turn: dict) -> list[str]:
    """Validate the complete attempt chain against the unchanged v0.1 validator."""
    i = turn.get("turn_index")
    errors = []
    if turn.get("retrieval_status") != "MATCH":
        errors.append(f"Turn {i}: final gate must produce retrieved citable evidence")
        return errors
    attempts = turn.get("generation_attempts")
    if not isinstance(attempts, list) or len(attempts) not in (1, 2):
        return [f"Turn {i}: expected one or two generation attempts"]
    if turn.get("quote_retry_count") != len(attempts)-1:
        errors.append(f"Turn {i}: retry count does not match attempt log")
    if turn.get("quote_retry_policy") != retry.VERSION:
        errors.append(f"Turn {i}: unexpected retry policy")
    hits=turn.get("retrieved_passages") or []
    for k, attempt in enumerate(attempts):
        raw=attempt.get("raw_model_answer")
        if not isinstance(raw,str):
            errors.append(f"Turn {i} attempt {k+1}: missing raw generated text")
            continue
        actual_ok, actual_refs, actual_status = gate.v01.validate_generated(raw,hits)
        if (attempt.get("accepted") != bool(actual_ok) or
            attempt.get("citation_validation") != actual_status or
            attempt.get("verified_citation_indices") != (actual_refs if actual_ok else [])):
            errors.append(f"Turn {i} attempt {k+1}: validator replay differs")
        if not isinstance(attempt.get("actual_model_prompt_sha256"),str) or len(attempt["actual_model_prompt_sha256"]) != 64:
            errors.append(f"Turn {i} attempt {k+1}: malformed prompt SHA")
    if len(attempts)==2:
        if attempts[0].get("accepted") is not False or attempts[0].get("citation_validation") != retry.NONEXACT_QUOTE_REASON:
            errors.append(f"Turn {i}: retry was not authorized by non-exact quotation rejection")
        if attempts[0].get("actual_model_prompt_sha256") == attempts[1].get("actual_model_prompt_sha256"):
            errors.append(f"Turn {i}: constrained retry prompt fingerprint did not change")
    last=attempts[-1]
    pairs=(('raw_model_answer','raw_model_answer'),('citation_validation','citation_validation'),
           ('verified_citation_indices','verified_citation_indices'),('actual_model_prompt_sha256','actual_model_prompt_sha256'),
           ('generated_tokens','generated_tokens'),('input_tokens','input_tokens'))
    for outer, inner in pairs:
        if turn.get(outer) != last.get(inner):
            errors.append(f"Turn {i}: selected {outer} differs from final recorded attempt")
    accepted=turn.get("accepted_answer")
    if last.get("accepted") and accepted != last.get("raw_model_answer"):
        errors.append(f"Turn {i}: accepted answer does not equal validated generated text")
    if not last.get("accepted") and accepted is not None:
        errors.append(f"Turn {i}: rejected generation was displayed as accepted")
    return errors


def audit(repo: Path, trace: Path, require_turns: int):
    if hashfile(repo/"src/evaluation/s1_source_aware_phase1_audit_v0_1.py") != ORIGINAL_AUDIT_SHA256:
        raise ValueError("Frozen original source-aware auditor bytes do not match evidence-package pin")
    gate.checked_context(repo)  # validates the existing model/prompt/configuration/code pins, no model loaded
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
        if h.get("generation_retry_policy") != retry.VERSION:
            problems.append("Quote retry policy provenance mismatch")
        expected={"source_aware_chat_cli_sha256":hashfile(repo/"src/inference/s1_source_aware_chat_v0_2.py"),
                  "source_aware_original_cli_sha256":gate.ORIGINAL_CHAT_SHA256,
                  "quote_retry_code_sha256":hashfile(repo/"src/inference/s1_quote_retry_v0_2.py")}
        for k,v in expected.items():
            if (h.get("hashes") or {}).get(k) != v:
                problems.append(f"Pinned runtime hash mismatch: {k}")
    if len(turns) != require_turns:
        problems.append(f"Expected {require_turns} conversation turns; found {len(turns)}")
    if [t.get("turn_index") for t in turns] != list(range(1,len(turns)+1)):
        problems.append("Non-sequential turn indices")
    for turn in turns:
        problems.extend(check_attempts(turn))
    accepted=[t for t in turns if t.get('retrieval_status')=='MATCH' and
              isinstance(t.get('accepted_answer'),str) and t['accepted_answer'].strip() and
              t.get('citation_validation') == 'PASS_MECHANICAL_CITATION_CHECKS_ONLY']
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
                   "attempt_counts":[len(t.get('generation_attempts',[])) for t in turns],
                   "problems":problems,
                   "limitations":["This is only mechanical/replay/quotation verification, NOT semantic correctness.",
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
                          'turns_checked':report['turns_checked'], 'retries':report['quote_retry_total'],
                          'report':str(out),'human_review':str(csvpath), 'problems':report['problems']},indent=2))
        return 0 if not report['problems'] else 1
    except (OSError,ValueError,RuntimeError,ImportError) as exc:
        print(f'S1 FINAL GATE AUDIT BLOCKED: {type(exc).__name__}: {exc}',file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
