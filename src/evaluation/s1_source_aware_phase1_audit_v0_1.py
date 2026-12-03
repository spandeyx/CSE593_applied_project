#!/usr/bin/env python3
"""Versioned mechanical source/citation audit for source-aware S1 traces.

Does not modify frozen S1 auditors. Human philosophical claim support and
Socrates-vs-character/imagined Laws attribution remain independent review gates.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'corpus_structure'))
sys.path.insert(0, str(HERE.parent / 'retrieval'))
import s1_crito_canonical_expansion_v0_1 as expansion
import s1_source_aware_bm25_v0_1 as aware

E_MARK = re.compile(r'\[E(\d+)\]')
UNVERIFIED_STE = re.compile(r'(?<![A-Za-z\d])\d{3}[a-e](?![A-Za-z\d])|\bStephanus\b', re.I)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit_trace(repo: Path, trace: Path):
    index = expansion.load_versioned_index(repo)
    idx_path = repo / expansion.INDEX_REL
    registry = aware.source_registry(index, json.loads((repo/'configs/s1/s1_source_aware_aliases_v0_1.json').read_text(encoding='utf-8')))
    docs = {d['passage_id']: d for d in index['documents']}
    events = [json.loads(s) for s in trace.read_text(encoding='utf-8').splitlines() if s.strip()]
    starts = [e for e in events if e.get('event') == 's1_session_start']
    turns = [e for e in events if e.get('event') == 'turn']
    if len(starts) != 1 or not turns:
        raise ValueError('Expected exactly one session header and at least one turn')
    header = starts[0]
    problems = []
    checks = []
    review = []
    if header.get('canonical_input_sha256') != index['input_file_sha256']:
        problems.append('Expanded source SHA mismatch')
    if header.get('canonical_index_sha256') != sha(idx_path):
        problems.append('Expanded index SHA mismatch')
    if header.get('corpus_expansion_version') != expansion.VERSION:
        problems.append('Incorrect corpus expansion version')
    if header.get('schema_version') != 'S1_SOURCE_AWARE_CHAT_V0_1':
        problems.append('Incorrect source-aware session version')
    if header.get('source_registry_sha256') != registry['registry_sha256']:
        problems.append('Source registry fingerprint mismatch')
    for turn in turns:
        i = turn.get('turn_index')
        scope = turn.get('source_interpretation') or {}
        scope_ids = scope.get('explicit_source_ids', [])
        mode = turn.get('retriever')
        expected_mode = aware.MODE if scope_ids else ("AMBIGUOUS_NO_SILENT_FILTER" if scope.get('needs_clarification') else aware.LEGACY_MODE)
        if mode != expected_mode or turn.get('crossencoder_called') is not False:
            problems.append(f'Turn {i}: wrong retrieval mode or neural reranker invoked')
        if scope.get('registry_sha256') != registry['registry_sha256'] or turn.get('source_registry_sha256') != registry['registry_sha256']:
            problems.append(f'Turn {i}: registry provenance mismatch')
        if turn.get('retrieval_query') != (turn.get('retrieval_diagnostics') or {}).get('semantic_query'):
            problems.append(f'Turn {i}: search query diagnostic mismatch')
        # Replay all retrieval decisions and scores from immutable index+code.
        # This validates that logged candidates were produced by the algorithm,
        # rather than only checking that IDs happen to exist in the corpus.
        previous_user=turn.get('retrieval_previous_user_question')
        legacy_query=turn.get('retrieval_legacy_query')
        if not isinstance(turn.get('user'),str) or not isinstance(legacy_query,str):
            problems.append(f'Turn {i}: missing query replay provenance')
        elif legacy_query != turn['user'] + (' ' + previous_user if previous_user else ''):
            problems.append(f'Turn {i}: inconsistent legacy query reconstruction')
        else:
            replay=aware.retrieve(index,turn['user'],registry,
                  previous_user_question=previous_user,legacy_query=legacy_query)
            if (replay['mode'] != mode or replay['interpretation'] != scope or
                    replay['diagnostics']['candidate_pool_passage_ids'] != turn.get('bm25_candidate_pool_passage_ids') or
                    replay['diagnostics']['selected_top4_passage_ids'] != turn.get('bm25_pool_top4_passage_ids') or
                    replay['selected'] != turn.get('retrieved_passages') or
                    replay['context_neighbors'] != turn.get('context_neighbors_non_citable')):
                problems.append(f'Turn {i}: source interpretation, ranked candidates, or context are not reproducible')
        hits = turn.get('retrieved_passages', [])
        if not isinstance(hits, list) or len(hits) > 4:
            problems.append(f'Turn {i}: invalid cited evidence array')
            continue
        ids = [h.get('passage_id') for h in hits]
        candidate_ids = turn.get('bm25_candidate_pool_passage_ids')
        if (turn.get('bm25_pool_top4_passage_ids') != ids or not isinstance(candidate_ids, list)
                or candidate_ids[:len(hits)] != ids or len(candidate_ids) > 20):
            problems.append(f'Turn {i}: retrieved top4 are not the recorded pool prefix')
        if scope_ids and any(h.get('source_id') not in scope_ids for h in hits):
            problems.append(f'Turn {i}: source scope violated')
        if len(scope_ids) > 1 and turn.get('retrieval_status') == 'MATCH':
            if any(not any(h.get('source_id') == sid for h in hits) for sid in scope_ids):
                problems.append(f'Turn {i}: comparison missing requested source')
        for j,h in enumerate(hits, 1):
            doc = docs.get(h.get('passage_id'))
            if not doc:
                problems.append(f'Turn {i}: unknown passage {h.get("passage_id")}')
                continue
            a,b = h.get('start_char'),h.get('end_char')
            exact = isinstance(a,int) and isinstance(b,int) and 0 <= a < b <= len(doc['text']) and h.get('excerpt') == doc['text'][a:b]
            provenance = ((h.get('text_sha256'),h.get('source_id'),h.get('work'),h.get('speaker')) ==
                          (doc['text_sha256'],doc['source_id'],doc['work'],doc['explicit_speaker']))
            if not exact or not provenance:
                problems.append(f'Turn {i}: source or speaker provenance invalid for {doc["passage_id"]}')
            checks.append({'turn_index':i,'marker':f'[E{j}]', 'passage_id':doc['passage_id'],
                           'source_exact':bool(exact),'speaker_metadata_exact':bool(provenance)})
        for n in turn.get('context_neighbors_non_citable', []):
            d = docs.get(n.get('passage_id'))
            a,b = n.get('start_char'),n.get('end_char')
            if (not d or n.get('citable') is not False or n.get('context_only') is not True or
                not isinstance(a,int) or not isinstance(b,int) or not (0<=a<b<=len(d['text'])) or
                n.get('excerpt') != d['text'][a:b] or n.get('text_sha256') != d['text_sha256'] or
                n.get('speaker') != d['explicit_speaker']):
                problems.append(f'Turn {i}: invalid non-citable neighboring context')
        if turn.get('retrieval_status') != 'MATCH':
            # Deliberate refusal is valid safety behavior, but not a successful cited answer.
            review.append({'turn_index':i,'marker':'','passage_id':'','work':'',
                           'claim_supported_YES_NO_QUALIFIED':'','speaker_attribution_YES_NO_UNCLEAR':'',
                           'generated_quote_exact_YES_NO_UNCLEAR':'',
                           'reviewer_notes':'No accepted cited answer; must not count as freeze-quality evidence.'})
            continue
        answer = turn.get('accepted_answer')
        if not isinstance(answer,str) or not answer.strip():
            problems.append(f'Turn {i}: no accepted citation-checked answer')
            continue
        marks = sorted({int(k) for k in E_MARK.findall(answer)})
        if not marks or any(m<1 or m>len(hits) for m in marks):
            problems.append(f'Turn {i}: invalid or missing evidence markers')
        if marks != sorted(turn.get('verified_citation_indices') or []):
            problems.append(f'Turn {i}: original citation validator does not match markers')
        if turn.get('citation_validation') != 'PASS_MECHANICAL_CITATION_CHECKS_ONLY':
            problems.append(f'Turn {i}: original mechanical citation validator did not pass')
        if UNVERIFIED_STE.search(answer):
            problems.append(f'Turn {i}: unverified Stephanus-style citation detected')
        for m in marks:
            if 1<=m<=len(hits):
                h=hits[m-1]
                review.append({'turn_index':i, 'marker':f'[E{m}]','passage_id':h['passage_id'],
                    'work':h['work'],'claim_supported_YES_NO_QUALIFIED':'',
                    'speaker_attribution_YES_NO_UNCLEAR':'','generated_quote_exact_YES_NO_UNCLEAR':'',
                    'reviewer_notes': 'Must manually check the generated claim and any quoted words against the full canonical passage.'})
    matched = [t for t in turns if t.get('retrieval_status') == 'MATCH']
    return {
        'audit': 'S1_SOURCE_AWARE_PHASE1_TRACE_AUDIT_V0_1',
        'status': 'BLOCKED' if problems else ('PASS_MECHANICAL_HUMAN_REVIEW_PENDING' if matched else 'NO_CITED_RESPONSES'),
        'source_sha256': index['input_file_sha256'], 'index_sha256': sha(idx_path),
        'source_registry_sha256': registry['registry_sha256'], 'trace_sha256': sha(trace),
        'turns_checked':len(turns),'accepted_cited_turns':len(matched),
        'evidence_checks':checks,'problems':problems,
        'limitations':['Citation IDs/offsets/metadata only. Generated quotations need separate exact-text review.',
            'Philosophical entailment and speaker stance remain human-review decisions.',
            'No retrieval-relevance grade or retrieval improvement is inferred from a valid transcript.']
    }, review


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['audit-trace'])
    p.add_argument('--repo-root', default='.')
    p.add_argument('--trace-file', required=True)
    p.add_argument('--out-file',required=True)
    args=p.parse_args(argv)
    repo=Path(args.repo_root).resolve()
    trace=Path(args.trace_file)
    if not trace.is_absolute():trace=repo/trace
    out=Path(args.out_file)
    if not out.is_absolute():out=repo/out
    reviewpath=out.with_name(out.stem+'_human_review.csv')
    try:
        if out.exists() or reviewpath.exists():
            raise FileExistsError('Audit outputs already exist; supply a new --out-file')
        report, review=audit_trace(repo,trace)
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('x',encoding='utf-8') as f:
            json.dump(report,f,ensure_ascii=False,indent=2);f.write('\n')
        keys=['turn_index','marker','passage_id','work','claim_supported_YES_NO_QUALIFIED',
              'speaker_attribution_YES_NO_UNCLEAR','generated_quote_exact_YES_NO_UNCLEAR','reviewer_notes']
        with reviewpath.open('x',newline='',encoding='utf-8') as f:
            w=csv.DictWriter(f,fieldnames=keys);w.writeheader();w.writerows(review)
        print(json.dumps({'status':report['status'],'report':str(out),'human_review':str(reviewpath),
             'problems':report['problems'],'turns_checked':report['turns_checked']},indent=2))
        return 0 if not report['problems'] else 1
    except (OSError,ValueError,RuntimeError,ImportError) as e:
        print(f'S1 PHASE1 AUDIT BLOCKED: {type(e).__name__}: {e}',file=sys.stderr)
        return 2

if __name__=='__main__':sys.exit(main())
