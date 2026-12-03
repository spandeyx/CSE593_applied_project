#!/usr/bin/env python3
"""Read-only paired evaluation of frozen VideoAvatar S1 BM25 retrieval outputs.

This file MUST NOT load a retriever, model, or index. It evaluates existing
reviewed CSVs and the existing 40-query scope diagnostic JSON only.
"""
import argparse
import collections
import csv
import hashlib
import json
import math
import random
import statistics
import sys
from pathlib import Path

ORIGINAL_CSV = ('results/s1/source_aware_phase1_v0_1/comparison_original_bm25_v0_1/'
    'review_v0_2/original_expanded_bm25_top4_INDEPENDENT_SECOND_PASS_v0_2.csv')
SOURCE_AWARE_CSV = ('data/evaluation/s1/paired_eval_v0_1/'
    'source_aware_40_top4_calibrated_v0_1.csv')
PROBE_JSON = 'data/evaluation/s1/paired_eval_v0_1/probe_40_scope_v0_1.json'
OUTPUT_DIR = 'results/s1/source_aware_phase1_v0_1/paired_evaluation_v0_1'
PINNED_SHA256 = {
    'original_review_csv': '8a3a883ff5276845ff5ec505ebb6d10f779058850dae12546541c384e1c38a52',
    'source_aware_review_csv': 'f6ebe6853f38502ee73a4fb4b9089944f64d38d5627b72ffe732b1b2aa36765e',
    'scope_probe_json': '8c5327e32a422d9564dfd1f0a692cb397621e2af63e5aa35d1513ba556a342b4',
}
CATEGORY_ORDER = ('explicit_single', 'comparison', 'unscoped', 'ambiguous_followup')
OUTPUTS = (
    's1_paired_metrics_v0_1.json',
    's1_paired_per_query_v0_1.csv',
    'S1_PAIRED_RETRIEVAL_DECISION_V0_1.md',
    's1_paired_evaluation_provenance_v0_1.json',
)


def ensure(cond, description):
    if not cond:
        raise ValueError(description)


def read_csv(path):
    with path.open(newline='', encoding='utf-8-sig') as f:
        rdr = csv.DictReader(f)
        rows = list(rdr)
    return rows, rdr.fieldnames


def digest_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def mean(seq):
    return statistics.mean(seq) if seq else None


def gain_dcg(grades):
    return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(grades))


def paired_bootstrap_delta(pairs, seed=20261124, n_iterations=10000):
    """Exploratory descriptive 95% CI resampling entire queries as pairs."""
    if not pairs:
        return None
    rng = random.Random(seed)
    diffs = [float(b) - float(a) for a, b in pairs]
    n = len(diffs)
    values = []
    for _ in range(n_iterations):
        values.append(sum(diffs[rng.randrange(n)] for _ in range(n)) / n)
    values.sort()
    return [round(values[int(0.025*(n_iterations-1))], 6),
            round(values[int(0.975*(n_iterations-1))], 6)]


def required_pair_key(r):
    return r['query_id'], r['passage_id']


def evaluate(original_path, aware_path, probe_path):
    inputs = {'original_review_csv': original_path, 'source_aware_review_csv': aware_path,
              'scope_probe_json': probe_path}
    hashes = {name: digest_file(p) for name, p in inputs.items()}
    for name, expected in PINNED_SHA256.items():
        ensure(hashes[name] == expected, f'PINNED FILE SHA-256 MISMATCH: {name}: {hashes[name]}')
    a, a_fields = read_csv(original_path)
    b, b_fields = read_csv(aware_path)
    report = json.loads(probe_path.read_text(encoding='utf-8'))
    ensure(len(a) == 156 and len(b) == 160, 'Unexpected result counts; expected A=156, B=160')
    ensure(report['query_count'] == 40 and len(report['per_query']) == 40, 'Probe query count mismatch')
    ensure(report['scope_expectations_passed'] == 40 and report['unscoped_parity_passed'] == 15,
           'Pinned smoke-test report does not match accepted values')
    req = {'query_id', 'category', 'question', 'rank', 'passage_id', 'work',
           'speaker_status', 'canonical_full_text', 'relevance_grade_0_1_2',
           'context_reason_code', 'reviewer_notes', 'review_status'}
    ensure(req.issubset(a_fields) and req.issubset(b_fields), 'Missing required CSV columns')
    ensure({'canonical_text_sha256', 'transfer_provenance', 'configuration'}.issubset(a_fields),
           'Missing original review provenance columns')
    ensure(all(r['configuration'] == 'A_ORIGINAL_EXPANDED_BM25' for r in a),
           'Unexpected A configuration')

    ids_a = [required_pair_key(r) for r in a]
    ids_b = [required_pair_key(r) for r in b]
    ensure(len(set(ids_a)) == len(a) and len(set(ids_b)) == len(b), 'Repeated question–passage pair')
    ensure(len(set(ids_a) & set(ids_b)) == 81, 'Unexpected overlapping pair count')
    ensure(len(set(ids_a) - set(ids_b)) == 75, 'Unexpected new pair count')
    assert len(set(ids_b) - set(ids_a)) == 79
    ensure(all(hashlib.sha256(r['canonical_full_text'].encode('utf-8')).hexdigest() ==
               r['canonical_text_sha256'] for r in a), 'Original passage text/hash mismatch')

    by_a, by_b = collections.defaultdict(list), collections.defaultdict(list)
    for r in a: by_a[r['query_id']].append(r)
    for r in b: by_b[r['query_id']].append(r)
    overlap = set(ids_a) & set(ids_b)
    map_a = {required_pair_key(r): r for r in a}
    map_b = {required_pair_key(r): r for r in b}
    compare_fields = ('question', 'category', 'work', 'speaker_status', 'canonical_full_text',
                      'relevance_grade_0_1_2', 'context_reason_code', 'reviewer_notes',
                      'review_status', 'review_confidence')
    for key in overlap:
        for fld in compare_fields:
            ensure(map_a[key][fld] == map_b[key][fld],
                   f'SHARED JUDGMENT CONFLICT {key} field={fld}')
    ensure(sum(r['transfer_provenance'] == 'EXACT_QUESTION_AND_PASSAGE_ID' for r in a) == 81,
           'Transferred judgment provenance count mismatch')
    ensure(sum(r['transfer_provenance'] == 'NEW_QUESTION_PASSAGE_PAIR' for r in a) == 75,
           'New judgment provenance count mismatch')
    ensure(all(r['relevance_grade_0_1_2'] in ('0','1','2','') for r in a+b),
           'Unexpected relevance grade')

    query_records = []
    for q in report['per_query']:
        qid, cat = q['query_id'], q['category']
        ensure(cat in CATEGORY_ORDER, f'Unknown query category {cat}')
        aa = sorted(by_a[qid], key=lambda r: int(r['rank']))
        bb = sorted(by_b[qid], key=lambda r: int(r['rank']))
        ensure(len(bb) == 4, f'Source-aware query {qid} did not retrieve four passages')
        ensure(len(aa) in (0,4), f'Original query {qid} unexpectedly has {len(aa)} passages')
        ensure([r['passage_id'] for r in aa] == q['legacy_top4_ids'],
               f'Original rank/ID mismatch on {qid}')
        ensure([r['passage_id'] for r in bb] == q['new_top4_ids'],
               f'Source-aware rank/ID mismatch on {qid}')
        for variant, entries in (('A',aa), ('B',bb)):
            ensure([int(r['rank']) for r in entries] == list(range(1,len(entries)+1)),
                   f'{qid}: {variant} rank sequence mismatch')
            for row in entries:
                ensure(row['question'] == q['question'] and row['category'] == cat,
                       f'{qid} {variant}: inconsistent question/category')

        blank = [r for r in aa + bb if r['relevance_grade_0_1_2'] == '']
        if blank:
            ensure(all(r['review_status'] == 'CONTEXT_REQUIRED_NOT_SCORED'
                       and r['context_reason_code'] != 'NONE' for r in blank),
                   f'Invalid unscored review row at {qid}')
            ensure(not any(r['relevance_grade_0_1_2'] for r in aa+bb),
                   f'Mixed assessable and context-dependent pairs {qid}')
        else:
            ensure(all(r['context_reason_code'] == 'NONE' for r in aa+bb),
                   f'Graded passage has context-reason at {qid}')

        ids_expected = set(q['expected_source_ids'])
        source_for = lambda row: row['passage_id'].split('__',1)[0]
        def source_counts(rs):
            return collections.Counter(source_for(r) for r in rs)
        for arm, rs, expected_count in [('A',aa,q['legacy_source_counts']),
                                        ('B',bb,q['new_source_counts'])]:
            # Provider's legacy_source_counts for explicit single may list only the
            # queried source and omit unrelated works, hence compare queried IDs only.
            observed = source_counts(rs)
            for source_id in ids_expected:
                ensure(observed.get(source_id,0) == expected_count.get(source_id,0),
                       f'{qid}: {arm} source count mismatch for {source_id}')
        def arm_quality(rows, ideal):
            grades = [int(r['relevance_grade_0_1_2']) for r in rows]
            ensure(len(grades)==4, 'Quality scores require four retrieved items')
            return {'precision_partial_at4': sum(g>=1 for g in grades)/4,
                    'precision_direct_at4': sum(g==2 for g in grades)/4,
                    'hit_direct_at4': int(2 in grades),
                    'reciprocal_rank_first_direct_at4': next((1/(i+1) for i,g in enumerate(grades) if g==2),0.0),
                    'pooled_ndcg_at4': (gain_dcg(grades)/ideal if ideal else None),
                    'grade_count_0': grades.count(0),'grade_count_1':grades.count(1),
                    'grade_count_2':grades.count(2),
                    'relevance_grade_vector': ''.join(str(g) for g in grades)}
        pooled_relevant=collections.Counter()
        row = {'query_id': qid, 'category': cat, 'question': q['question'],
               'review_assessable': not blank, 'original_returned': len(aa),
               'source_aware_returned': len(bb),
               'legacy_mean_ms': q['legacy_bm25_ms'],
               'source_aware_mean_ms': q['new_bm25_ms'],
               'source_scope_expected': q['expected_source_ids'],
               'source_scope_decision':q['actual_decision'],
               'legacy_matches_all_named_sources': (len(ids_expected)>0 and all(source_counts(aa).get(sid,0)>0 for sid in ids_expected)),
               'aware_matches_all_named_sources': (len(ids_expected)>0 and all(source_counts(bb).get(sid,0)>0 for sid in ids_expected)),
               'legacy_all_top4_in_named_source': (cat=='explicit_single' and len(aa)==4 and all(source_for(r) in ids_expected for r in aa)),
               'aware_all_top4_in_named_source': (cat=='explicit_single' and len(bb)==4 and all(source_for(r) in ids_expected for r in bb)),
               'unchanged_top4_ids': [r['passage_id'] for r in aa] == [r['passage_id'] for r in bb],
               'missing_context': sorted({r['context_reason_code'] for r in blank}),
               'legacy_top4_ids': q['legacy_top4_ids'], 'aware_top4_ids': q['new_top4_ids']}
        if not blank:
            pool = {r['passage_id']:int(r['relevance_grade_0_1_2']) for r in aa+bb}
            ideal = gain_dcg(sorted(pool.values(),reverse=True)[:4])
            row['pooled_judgment_count'] = len(pool)
            row['pooled_any_positive'] = ideal>0
            row['A']=arm_quality(aa, ideal)
            row['B']=arm_quality(bb, ideal)
            if cat=='comparison':
                def work_direct_cov(rows, threshold):
                    return all(any(source_for(r)==sid and int(r['relevance_grade_0_1_2'])>=threshold
                                   for r in rows) for sid in ids_expected)
                row['A']['direct_evidence_all_works']=work_direct_cov(aa, 2)
                row['B']['direct_evidence_all_works']=work_direct_cov(bb, 2)
                row['A']['partial_evidence_all_works']=work_direct_cov(aa, 1)
                row['B']['partial_evidence_all_works']=work_direct_cov(bb, 1)
        else:
            row['pooled_judgment_count']=None
            row['pooled_any_positive']=None
            row['A']=None
            row['B']=None
        query_records.append(row)

    ensure(len(query_records)==40,'Missing queries')
    assessable = [q for q in query_records if q['review_assessable']]
    excluded = [q for q in query_records if not q['review_assessable']]
    ensure(len(assessable)==32 and len(excluded)==8, 'Unexpected scored/context query split')
    ensure([q['query_id'] for q in excluded] ==
           ['phase1_q31','phase1_q32','phase1_q33','phase1_q34','phase1_q36','phase1_q38','phase1_q39','phase1_q40'],
           'Context exclusions differ from the source review')
    ensure(next(q for q in query_records if q['query_id']=='phase1_q39')['original_returned']==0,
           'q39 original empty-retrieval not preserved')

    def summarize(items, cat):
        subset = [q for q in items if q['category']==cat] if cat!='all' else items
        fields=['precision_partial_at4','precision_direct_at4','hit_direct_at4',
                'reciprocal_rank_first_direct_at4', 'pooled_ndcg_at4']
        result={'assessable_questions':len(subset)}
        for fld in fields:
            pairs=[(q['A'][fld],q['B'][fld]) for q in subset if
                   q['A'][fld] is not None and q['B'][fld] is not None]
            d = [right-left for left,right in pairs]
            result[fld] = {'n':len(pairs), 'original':round(mean([p[0] for p in pairs]),6) if pairs else None,
                           'source_aware':round(mean([p[1] for p in pairs]),6) if pairs else None,
                           'delta':round(mean(d),6) if d else None,
                           'improved_queries':sum(v>1e-12 for v in d),
                           'worse_queries':sum(v < -1e-12 for v in d),
                           'unchanged_queries':sum(abs(v)<=1e-12 for v in d),
                           'paired_bootstrap_95pct_delta_exploratory':paired_bootstrap_delta(pairs) if cat=='all' else None}
        return result
    quality = {typ:summarize(assessable, typ) for typ in ('all',)+CATEGORY_ORDER}
    scope = {}
    for typ in CATEGORY_ORDER:
        sub = [q for q in query_records if q['category']==typ]
        t = {'queries':len(sub)}
        if typ=='explicit_single':
            t.update({'A_all_top4_requested_work':sum(q['legacy_all_top4_in_named_source'] for q in sub),
                      'B_all_top4_requested_work':sum(q['aware_all_top4_in_named_source'] for q in sub)})
        if typ=='comparison':
            t.update({'A_both_requested_works_present':sum(q['legacy_matches_all_named_sources'] for q in sub),
                      'B_both_requested_works_present':sum(q['aware_matches_all_named_sources'] for q in sub),
                      'A_both_works_directly_supported':sum(q['A']['direct_evidence_all_works'] for q in sub),
                      'B_both_works_directly_supported':sum(q['B']['direct_evidence_all_works'] for q in sub),
                      'A_both_works_at_least_partial':sum(q['A']['partial_evidence_all_works'] for q in sub),
                      'B_both_works_at_least_partial':sum(q['B']['partial_evidence_all_works'] for q in sub)})
        scope[typ]=t
    latency = {'scope':'Reported internal first-stage BM25 durations only, single development probe; no end-to-end latency measurement'}
    for typ in ('all',)+CATEGORY_ORDER:
        sub=[q for q in query_records if typ=='all' or q['category']==typ]
        aa=[q['legacy_mean_ms'] for q in sub];bb=[q['source_aware_mean_ms'] for q in sub]
        latency[typ]={'questions':len(sub),'original_mean_ms':round(mean(aa),6),
                      'source_aware_mean_ms':round(mean(bb),6),
                      'delta_ms':round(mean([v-u for u,v in zip(aa,bb)]),6),
                      'original_median_ms':round(statistics.median(aa),6),
                      'source_aware_median_ms':round(statistics.median(bb),6)}
    metrics = {
        'status':'PASS_PAIRED_RETRIEVAL_AUDIT_DEVELOPMENT_SET',
        'comparison':'Original expanded BM25 versus source-aware expanded BM25',
        'corpus_passages':3566,
        'corpus_sha256':report['expanded_corpus_sha256'],
        'input_sha256':hashes,
        'query_count':40,
        'assessable_queries':len(assessable),
        'context_dependent_excluded_queries':len(excluded),
        'original_returned_passages':len(a),
        'source_aware_returned_passages':len(b),
        'shared_question_passage_judgments':len(overlap),
        'shared_judgment_conflicts':0,
        'original_only_question_passage_pairs':75,
        'source_aware_only_question_passage_pairs':79,
        'original_no_result_query_ids':[q['query_id'] for q in query_records if q['original_returned']==0],
        'judgment_status':{
          'original_arm':'User approved 2026-11-24 the original expanded-BM25 second-pass v0.2 grades; AI-assisted origins preserved in row metadata',
          'source_aware_arm':'Calibrated AI-assisted grades, five individually marked human accepted; other row statuses retained',
          'method':'Neither arm is a new independent blinded held-out relevance study'},
        'relevance_metrics':quality,
        'source_compliance_and_comparison_coverage':scope,
        'latency_ms':latency,
        'not_estimable':{
          'Recall@4/Recall@20':'No exhaustive judged relevant-passage denominator; only the union of displayed top-four passages is judged',
          'MRR@10':'Only top-four rankings available; only reciprocal rank of first direct evidence at 4 is reported',
          'Corpus-wide nDCG':'Pooled nDCG uses an ideal ordering within the observed A/B top-four union, not all possibly relevant passages',
          'Claim entailment or persona fidelity':'No live generated answers or independently verified support relations in this retrieval comparison'},
        'limitations':[
          'Development-authored 40 queries, not a held-out external sample.',
          'Eight antecedent-dependent queries excluded from graded comparisons; retrieval source-scope smoke tests still include them.',
          'Three assessable queries have no positive passage in either top-four union; excluded from pooled nDCG mean.',
          'User approval of AI-generated grades is not independent blind annotation.',
          'No statistical generalization claim from exploratory paired bootstrap confidence intervals.',
          'Source compliance cannot establish correct dramatic speaker, philosophical stance, or citation support.',
          'Unscoped result parity is the intended behavior, not independent evidence of semantic improvement.'
        ]}
    return metrics, query_records


def csv_rows(records):
    cols=['query_id','category','question','assessable','reason_if_not_assessable',
          'A_returned','B_returned','A_ranks','B_ranks','A_relevant_at4','B_relevant_at4',
          'A_direct_at4','B_direct_at4','A_hit_direct_at4','B_hit_direct_at4',
          'A_first_direct_rr_at4','B_first_direct_rr_at4',
          'A_pooled_ndcg_at4','B_pooled_ndcg_at4',
          'A_covers_requested_sources','B_covers_requested_sources',
          'A_both_works_direct','B_both_works_direct','legacy_bm25_ms','source_aware_bm25_ms']
    out=[]
    for q in records:
        A=q['A'] or {};B=q['B'] or {}
        fm = lambda d,k: (round(d[k],6) if isinstance(d.get(k),(float,int)) else d.get(k,''))
        row={'query_id':q['query_id'],'category':q['category'],'question':q['question'],
             'assessable':int(q['review_assessable']),
             'reason_if_not_assessable':'/'.join(q['missing_context']),
             'A_returned':q['original_returned'],'B_returned':q['source_aware_returned'],
             'A_ranks':A.get('relevance_grade_vector',''), 'B_ranks':B.get('relevance_grade_vector',''),
             'A_relevant_at4':fm(A,'precision_partial_at4'),'B_relevant_at4':fm(B,'precision_partial_at4'),
             'A_direct_at4':fm(A,'precision_direct_at4'),'B_direct_at4':fm(B,'precision_direct_at4'),
             'A_hit_direct_at4':fm(A,'hit_direct_at4'),'B_hit_direct_at4':fm(B,'hit_direct_at4'),
             'A_first_direct_rr_at4':fm(A,'reciprocal_rank_first_direct_at4'),
             'B_first_direct_rr_at4':fm(B,'reciprocal_rank_first_direct_at4'),
             'A_pooled_ndcg_at4':fm(A,'pooled_ndcg_at4'),
             'B_pooled_ndcg_at4':fm(B,'pooled_ndcg_at4'),
             'A_covers_requested_sources':int(q['legacy_matches_all_named_sources']),
             'B_covers_requested_sources':int(q['aware_matches_all_named_sources']),
             'A_both_works_direct': A.get('direct_evidence_all_works',''),
             'B_both_works_direct': B.get('direct_evidence_all_works',''),
             'legacy_bm25_ms':q['legacy_mean_ms'],
             'source_aware_bm25_ms':q['source_aware_mean_ms']}
        out.append(row)
    return cols, out


def markdown(metrics):
    m=metrics['relevance_metrics']['all']
    def disp(field):
        r=m[field]
        return f"{r['original']:.4f} | {r['source_aware']:.4f} | {r['delta']:+.4f} | {r['n']}"
    c=metrics['source_compliance_and_comparison_coverage']
    lat=metrics['latency_ms']['all']
    return f'''# VideoAvatar S1 — Controlled paired retrieval evaluation v0.1

**Decision:** `PHASE1_SOURCE_AWARE_RETRIEVAL_SUPPORTED_ON_DEVELOPMENT_SET`  
**S1 freeze:** `PENDING_FINAL_LIVE_QWEN_CITATION_AND_CLAIM_SUPPORT_AUDIT`  
**Phase 2 hybrid/semantic retrieval:** `DEFERRED_NOT_AN_AUTOMATIC_FREEZE_BLOCKER`

## Evaluation design

Both systems use the **same 3,566-passage expanded canonical corpus**, fixed 40 development-authored questions, original passage boundaries and frozen retrieved top-four rankings. The original expanded BM25 provides the comparison baseline; source-aware expanded BM25 changes source interpretation/scoping without retraining or changing the BM25 scorer. This analysis **reads only** the existing reviewed CSVs and 40-query retrieval report; it does not execute retrieval, model inference, or any index build.

**Paired integrity**: 156 original results, 160 source-aware results, 81 matching question–passage pairs with *zero conflicting grades, source texts or notes*. The original retriever returned **zero passages on q39**, preserved as a coverage defect. User approval of original-BM25 second-pass v0.2 judgments is recorded; neither arm is represented as an independent blinded annotation study. Source-aware ratings retain their original calibration/individual-acceptance status.

Eight context-dependent questions lack antecedents and have no valid ordinal relevance judgments: q31, q32, q33, q34, q36, q38, q39 and q40. They were **excluded from graded paired metrics**, leaving **32 assessable questions** (10 single-source, 10 comparisons, 10 unscoped, 2 assessable ambiguous queries). Source-routing tests retain all 40 questions.

### Paired relevance metrics (same 32 questions)

| Measure | Original BM25 | Source-aware BM25 | Δ B–A | N |
|---|---:|---:|---:|---:|
| Grade ≥1 Precision@4 | {disp('precision_partial_at4')} |
| Grade 2 Precision@4 | {disp('precision_direct_at4')} |
| Hit@4 (at least one Grade 2) | {disp('hit_direct_at4')} |
| RR@4 (first Grade 2, averaged) | {disp('reciprocal_rank_first_direct_at4')} |
| Pooled nDCG@4 | {disp('pooled_ndcg_at4')} |

**Pooled nDCG@4 definition:** nDCG uses gain `2^grade−1`, log2 rank discounts, and each query's unique *union of A/B top-four judged passages* as the relevance ideal. The pooled ideal is not comprehensive corpus ground truth. **Three questions have no positive judged passage in that pool**, so nDCG means use N=29, not 32. We do not compute corpus-wide Recall@4/20 or MRR@10 from unavailable judgments/ranks.

### Results by query type

| Category | N | A Grade2 P@4 | B Grade2 P@4 | Δ |
|---|---:|---:|---:|---:|
'''+''.join(f"| {category} | {metrics['relevance_metrics'][category]['assessable_questions']} | "
                   f"{metrics['relevance_metrics'][category]['precision_direct_at4']['original']:.4f} | "
                   f"{metrics['relevance_metrics'][category]['precision_direct_at4']['source_aware']:.4f} | "
                   f"{metrics['relevance_metrics'][category]['precision_direct_at4']['delta']:+.4f} |\n" for category in CATEGORY_ORDER)+f'''
The **unscoped** 10 questions have identical ranking outcomes and relevance scores across both systems by design; the gain concentrates in explicitly named and comparative questions. The query set was authored during development, so the result does **not** establish generalization to new user questions.

### Source correctness versus philosophical sufficiency

| Test | Original A | Source-aware B |
|---|---:|---:|
| 10 explicitly scoped questions with all four from requested dialogue | {c['explicit_single']['A_all_top4_requested_work']}/10 | {c['explicit_single']['B_all_top4_requested_work']}/10 |
| 10 two-dialogue questions with both requested dialogues represented | {c['comparison']['A_both_requested_works_present']}/10 | {c['comparison']['B_both_requested_works_present']}/10 |
| Comparisons with a directly relevant passage from **each** requested dialogue | {c['comparison']['A_both_works_directly_supported']}/10 | {c['comparison']['B_both_works_directly_supported']}/10 |

Source compliance improves strongly but cannot guarantee claim-level evidence relevance or dramatic speaker attribution. Some comparisons still fail to produce directly useful evidence from both works. Specifically, source-aware `q19`, unscoped `q21` and `q28` lack any positive judged passage in the pooled observed top-four, and unscoped `q26` remains a conceptual retrieval limitation. These are candidates for future diagnostic study, **not** license to silently change the frozen architecture now.

### Latency (reported diagnostic, not whole conversation)

Original BM25 mean {lat['original_mean_ms']:.3f} ms; source-aware BM25 mean {lat['source_aware_mean_ms']:.3f} ms; mean paired difference {lat['delta_ms']:+.3f} ms across 40 queries. These are single-run, internal BM25 timings from the supplied development probe; no hardware-controlled repeatability or end-to-end Qwen latency inference is justified.

### Research conclusion and bounded next action

1. **Accept Phase 1 as a useful retrieval source-scoping improvement** for the current development set; preserve all previous index and model artifacts.
2. **Do not commence semantic Phase 2 automatically.** It may become relevant if a future held-out evaluation or the final live Qwen session demonstrates consequential failures in unscoped conceptual discovery. Phase 1 is not a semantic reranker.
3. **Complete the outstanding S1 live integration audit:** a frozen-config two-turn Qwen session using source-aware expanded BM25, mechanical citation/source/hash validation, and human review of whether each cited passage supports the claim and properly attributes the speaker. Do not label the S1 system frozen until that gate passes.
4. If final integration passes, freeze the S1 development baseline with these limitations and proceed to **S2 supervised persona fine-tuning**, preserving the previously completed DAPT pilot as a separate experimental artifact.

### Limitations and responsible reporting

- Human signoff of AI-assisted annotation is not independent blinded adjudication; five source-aware passages were individually marked human accepted, the remainder preserve calibrated statuses.
- Development-authored, not held-out questions; eight question contexts unresolved.
- Top-four union incomplete for recall; nDCG's pooled ideal is bounded by observed A/B results.
- No claim that improved retrieval proves philosophical entailment, citation correctness of generated answers, or superior Socratic style.
- Bootstrap uncertainty intervals in the JSON are exploratory descriptive diagnostics; query independence and external validity are unverified.
- No retrieval configuration, corpus, or earlier approved evaluation was changed during this analysis.
'''


def path_arg(value, root):
    path = Path(value)
    return path if path.is_absolute() else root/path


def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root', default='.')
    ap.add_argument('--original-csv', default=ORIGINAL_CSV)
    ap.add_argument('--source-aware-csv', default=SOURCE_AWARE_CSV)
    ap.add_argument('--probe-json', default=PROBE_JSON)
    ap.add_argument('--out-dir', default=OUTPUT_DIR)
    ap.add_argument('--verify-only', action='store_true', help='Verify all inputs and print summary, no files written')
    args=ap.parse_args(argv)
    repo=Path(args.repo_root).resolve()
    original=path_arg(args.original_csv,repo)
    aware=path_arg(args.source_aware_csv,repo)
    probe=path_arg(args.probe_json,repo)
    outdir=path_arg(args.out_dir,repo)
    try:
        for p in (original,aware,probe): ensure(p.is_file(),f'Missing input: {p}')
        metrics, records=evaluate(original,aware,probe)
        print('STATUS:',metrics['status'])
        print('Inputs:',len(records),'queries,',metrics['assessable_queries'],'scored,',
              metrics['context_dependent_excluded_queries'],'context excluded')
        print('Pairwise transferred labels:',metrics['shared_question_passage_judgments'],
              'conflicts:',metrics['shared_judgment_conflicts'])
        print('Grade2 P@4:',metrics['relevance_metrics']['all']['precision_direct_at4'])
        if args.verify_only:
            print('VERIFY-ONLY: No outputs written')
            return 0
        outpaths=[outdir/p for p in OUTPUTS]
        existing=[str(p) for p in outpaths if p.exists()]
        ensure(not existing, 'Refusing to overwrite existing outputs: '+', '.join(existing))
        outdir.mkdir(parents=True,exist_ok=True)
        cols, rows=csv_rows(records)
        assets={}
        assets[OUTPUTS[0]]=(json.dumps(metrics,ensure_ascii=False,indent=2)+'\n').encode('utf-8')
        import io
        s=io.StringIO(newline='')
        writer=csv.DictWriter(s,fieldnames=cols)
        writer.writeheader();writer.writerows(rows)
        assets[OUTPUTS[1]]=s.getvalue().encode('utf-8')
        assets[OUTPUTS[2]]=markdown(metrics).encode('utf-8')
        prov={
          'status':'PASS_COMPARISON_INPUT_AND_OUTPUT_HASH_AUDIT',
          'read_only_inputs':{
             'original_review_csv':{'path':str(original),'sha256':metrics['input_sha256']['original_review_csv']},
             'source_aware_review_csv':{'path':str(aware),'sha256':metrics['input_sha256']['source_aware_review_csv']},
             'scope_probe_json':{'path':str(probe),'sha256':metrics['input_sha256']['scope_probe_json']}},
          'original_index_or_corpus_modified':False,
          'retrieval_or_inference_executed':False,
          'relevance_label_mutations':0,
          'user_approval': 'Original expanded-BM25 second-pass v0.2 user-approved in chat 2026-11-24',
          'output_sha256':{name:hashlib.sha256(payload).hexdigest() for name,payload in assets.items()},
          'limitations':'No claim of blinded human annotation; see decision report.'}
        assets[OUTPUTS[3]]=(json.dumps(prov,indent=2)+'\n').encode('utf-8')
        created=[]
        try:
            for name,payload in assets.items():
                dest=outdir/name
                with dest.open('xb') as fd:fd.write(payload)
                created.append(dest)
        except Exception:
            for dest in created:dest.unlink(missing_ok=True)
            raise
        print('OUTPUT:',outdir)
        print('FILES:',', '.join(assets))
        return 0
    except (ValueError,FileNotFoundError,OSError,KeyError,TypeError) as exc:
        print('PAIRED EVALUATION BLOCKED:',exc,file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
