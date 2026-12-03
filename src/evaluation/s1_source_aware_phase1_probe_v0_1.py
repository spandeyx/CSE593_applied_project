#!/usr/bin/env python3
"""40-query source interpretation/coverage smoke evaluation; NOT relevance qrels.

Compares expanded BM25 on the same expanded corpus with the new source-aware
adapter. Does not infer graded relevance, recall or nDCG from source identity.
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from time import monotonic

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'retrieval'))
sys.path.insert(0,str(HERE.parent/'corpus_structure'))
import s1_crito_canonical_expansion_v0_1 as expansion
import s1_bm25_reranker_v0_2 as ranker
import s1_source_aware_bm25_v0_1 as aware

QUERIES_REL='data/evaluation/s1/s1_source_aware_phase1_probe_queries_v0_1.jsonl'
ALIAS_REL='configs/s1/s1_source_aware_aliases_v0_1.json'

def run(repo:Path):
    index=expansion.load_versioned_index(repo)
    registry=aware.source_registry(index,json.loads((repo/ALIAS_REL).read_text()))
    queries_path=repo/QUERIES_REL
    queries=[json.loads(l) for l in queries_path.read_text(encoding='utf-8').splitlines() if l.strip()]
    if len(queries)!=40 or len({q['query_id'] for q in queries})!=40:
        raise ValueError('Expected 40 unique query probes')
    work_to_sources={}
    for s in registry['sources']:
        work_to_sources.setdefault(s['work'].casefold(),[]).append(s['source_id'])
    rows=[]
    for q in queries:
        question=q['question']
        t0=monotonic()
        legacy=ranker.candidate_pool(index,question,candidate_k=20,tradition='PLATO')
        baseline_ms=round((monotonic()-t0)*1000,3)
        result=aware.retrieve(index,question,registry,previous_user_question=q.get('previous_user_question'))
        expected=sorted(set(sid for w in q['expected_works'] for sid in work_to_sources.get(w.casefold(), [])))
        if any(w.casefold() not in work_to_sources for w in q['expected_works']):
            raise ValueError('Expected source not in current corpus')
        actual=result['interpretation']['explicit_source_ids']
        scope_match=actual==expected and result['interpretation']['decision']==q['expected_decision']
        unscoped_parity=None
        if not expected and not result['interpretation']['needs_clarification']:
            unscoped_parity=result['selected']==legacy[:4] and result['candidate_pool']==legacy
        rows.append({'query_id':q['query_id'],'category':q['category'],'question':question,
            'expected_source_ids':expected,'actual_source_ids':actual,
            'expected_decision':q['expected_decision'],
            'actual_decision':result['interpretation']['decision'],
            'scope_expectation_met':scope_match,'unscoped_baseline_equal':unscoped_parity,
            'evidence_complete':result['evidence_complete'],
            'missing_sources':result['diagnostics']['missing_requested_source_ids'],
            'legacy_top4_ids':[h['passage_id'] for h in legacy[:4]],
            'new_top4_ids':[h['passage_id'] for h in result['selected']],
            'legacy_source_counts':{sid:sum(h['source_id']==sid for h in legacy[:4]) for sid in expected},
            'new_source_counts':result['diagnostics']['selected_counts_by_requested_source'],
            'legacy_bm25_ms':baseline_ms,
            'new_bm25_ms':round(result['diagnostics']['elapsed_seconds']*1000,3)})
    success=all(r['scope_expectation_met'] and r['unscoped_baseline_equal'] is not False for r in rows)
    return {'status':'PASS_SCOPE_AND_LEGACY_PARITY_PROBES' if success else 'REVIEW_SCOPE_PROBES',
        'benchmark_type':'SMOKE_SCOPE_ONLY_NOT_RELEVANCE_METRICS',
        'query_count':len(rows),'scope_expectations_passed':sum(r['scope_expectation_met'] for r in rows),
        'unscoped_parity_queries':sum(r['unscoped_baseline_equal'] is not None for r in rows),
        'unscoped_parity_passed':sum(r['unscoped_baseline_equal'] is True for r in rows),
        'query_file_sha256':hashlib.sha256(queries_path.read_bytes()).hexdigest(),
        'registry_sha256':registry['registry_sha256'],
        'expanded_corpus_sha256':index['input_file_sha256'],
        'important_limitations':['Queries and source-scope expectations are draft and need human review.',
             'Source match is not passage relevance, Recall@20 or nDCG.',
             'Question wording was authored during development; no independent held-out performance claim.'],
        'per_query':rows}

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',default='.')
    p.add_argument('--out-file',default='results/s1/source_aware_phase1_v0_1/probe_40_scope_v0_1.json')
    p.add_argument('--review-csv', help='Optional ungraded top-4 human relevance review sheet (new filename)')
    args=p.parse_args(argv)
    repo=Path(args.repo_root).resolve();out=Path(args.out_file)
    if not out.is_absolute():out=repo/out
    review_path=Path(args.review_csv) if args.review_csv else None
    if review_path and not review_path.is_absolute():review_path=repo/review_path
    try:
        if out.exists():raise FileExistsError('Refusing to overwrite existing probe report: '+str(out))
        if review_path and review_path.exists():raise FileExistsError('Refusing to overwrite review sheet: '+str(review_path))
        result=run(repo)
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('x',encoding='utf-8') as f:
            json.dump(result,f,indent=2,ensure_ascii=False);f.write('\n')
        print(json.dumps({k:v for k,v in result.items() if k!='per_query'},indent=2))
        print('REPORT:',out)
        if review_path:
            index=expansion.load_versioned_index(repo)
            docs={d['passage_id']:d for d in index['documents']}
            review_path.parent.mkdir(parents=True,exist_ok=True)
            fields=['query_id','category','question','rank','passage_id','work','speaker_status',
                    'canonical_full_text','relevance_grade_0_1_2','reviewer_notes']
            with review_path.open('x',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=fields);w.writeheader()
                for row in result['per_query']:
                    for rank,pid in enumerate(row['new_top4_ids'],1):
                        d=docs[pid]
                        w.writerow({'query_id':row['query_id'],'category':row['category'],
                            'question':row['question'],'rank':rank,'passage_id':pid,
                            'work':d['work'],'speaker_status':d['explicit_speaker']['status'],
                            'canonical_full_text':d['text'],
                            'relevance_grade_0_1_2':'','reviewer_notes':''})
            print('UNGRADED HUMAN REVIEW SHEET:',review_path)
        return 0 if result['status'].startswith('PASS') else 1
    except (OSError,ValueError,RuntimeError) as e:
        print('S1 PHASE1 PROBE BLOCKED:',e,file=sys.stderr)
        return 2
if __name__=='__main__':sys.exit(main())
