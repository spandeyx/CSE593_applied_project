#!/usr/bin/env python3
"""Predeclared DEVELOPMENT retrieval benchmark; no fabricated relevance labels.

Commands:
 prepare-pool: generate rankings and BLINDED CSV for independent graded annotation.
 evaluate: fail closed unless every pooled judgment is filled; report pooled Recall@4, MRR@10, nDCG@4.
Requires SAME immutable canonical index and queries for all three arms.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import math
import statistics
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'inference'))
sys.path.insert(0,str(HERE.parent/'retrieval'))
import s1_cli_v0_2 as s1
import s1_canonical_bm25_v0_1 as bm25
import s1_bm25_reranker_v0_2 as rank

QUERY_REL='data/evaluation/s1/s1_dev_retrieval_queries_v0_2.jsonl'
BASE='results/s1/v0_2/retrieval_dev'
ARMS=('bm25_v01','bm25_poolonly_v02','bm25_reranked_v02')


def h(b: bytes)->str:return hashlib.sha256(b).hexdigest()


def load_queries(path:Path)->list[dict]:
    qs=[json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]
    if not 8<=len(qs)<=20 or len({q['id'] for q in qs})!=len(qs):
        raise ValueError('Expected 8–20 uniquely identified predeclared queries')
    if any(not q.get('query') for q in qs):raise ValueError('Missing query text')
    return qs


def prepare(repo:Path,idxpath:Path,outdir:Path):
    cfg,_,pins=s1.load_context(repo)
    index=bm25.load_index(repo,idxpath)
    qpath=repo/QUERY_REL
    queries=load_queries(qpath)
    scorer=s1.scorer_for(cfg)
    if outdir.exists() and any(outdir.iterdir()):
        raise FileExistsError('Refusing to overwrite existing benchmark artifacts')
    outdir.mkdir(parents=True,exist_ok=True)
    run={'version':'s1_retrieval_dev_eval_v0_2','evaluation_scope':'DEVELOPMENT_ONLY_NOT_HELD_OUT',
         'query_file_sha256':h(qpath.read_bytes()),'canonical_source_sha256':index['input_file_sha256'],
         'canonical_index_sha256':h(idxpath.read_bytes()),'reranker_model_id':cfg['reranker_model_id'],
         'reranker_revision':cfg['reranker_revision'],'config_sha256':pins['s1_v02_config_sha256'],
         'candidate_k':cfg['candidate_k'],'top_k':cfg['top_k'],'arms':list(ARMS),'queries':[]}
    annotations=[]
    docs={d['passage_id']:d for d in index['documents']}
    for q in queries:
        arms=rank.retrieve_three_arms(index,q['query'],scorer,candidate_k=cfg['candidate_k'],
                                       top_k=cfg['top_k'],tradition=cfg['tradition'],
                                       max_excerpt_chars=cfg['max_excerpt_chars'])
        # MRR@10 requires genuine top-10 rankings, not just the four generator passages.
        # Blind annotation pool = union of top 10 per arm; never silently assume unjudged = 0.
        reordered=arms['reranked_full'][:10]
        full_bm25=bm25.search(index,q['query'],k=10,tradition=cfg['tradition'],max_excerpt_chars=cfg['max_excerpt_chars'])
        union={p['passage_id'] for p in (full_bm25+arms['candidate_pool'][:10]+reordered)}
        if not union:raise ValueError('No candidates to annotate: '+q['id'])
        for pid in sorted(union,key=lambda x:h((q['id']+'|'+x).encode())):
            doc=docs[pid]
            annotations.append({'query_id':q['id'],'query':q['query'],'passage_id':pid,
                                'work':doc['work'],'speaker_label':doc['explicit_speaker']['label'] or 'UNVERIFIED',
                                'full_canonical_passage':doc['text'],'text_sha256':doc['text_sha256'],
                                'relevance_0_1_2':'','reviewer_notes':''})
        run['queries'].append({'id':q['id'],'query':q['query'],'intent':q['intent'],
                               'pool_ids':sorted(union),
                               'ranks':{'bm25_v01':[r['passage_id'] for r in full_bm25],
                                        'bm25_poolonly_v02':[r['passage_id'] for r in arms['candidate_pool'][:10]],
                                        'bm25_reranked_v02':[r['passage_id'] for r in reordered]},
                               'latency_seconds':arms['latency_seconds'],
                               'candidate_pool_passage_ids':[r['passage_id'] for r in arms['candidate_pool']]})
        print(q['id'], 'pooled candidates:',len(union),'v01 top:',arms['bm25_v01'][0]['passage_id'] if arms['bm25_v01'] else '-')
    (outdir/'runs.json').write_text(json.dumps(run,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    with (outdir/'blind_qrels_TO_FILL.csv').open('x',newline='',encoding='utf-8') as f:
        writer=csv.DictWriter(f,fieldnames=list(annotations[0]));writer.writeheader();writer.writerows(annotations)
    print('PREPARED: DEVELOPMENT ONLY; human annotation required; rankings are hidden from CSV')
    print(outdir/'blind_qrels_TO_FILL.csv')


def metrics(ids:list[str],qrels:dict[str,int],k:int=4)->dict:
    positives={pid for pid,g in qrels.items() if g>0}
    relevant_at_k=sum(1 for pid in ids[:k] if pid in positives)
    recall=relevant_at_k/len(positives) if positives else None
    reciprocal=next((1/i for i,pid in enumerate(ids[:10],1) if pid in positives),0.0) if positives else None
    dcg=sum((2**qrels.get(pid,0)-1)/math.log2(i+1) for i,pid in enumerate(ids[:k],1))
    ideal=sorted(qrels.values(),reverse=True)[:k]
    idcg=sum((2**grade-1)/math.log2(i+1) for i,grade in enumerate(ideal,1))
    ndcg=dcg/idcg if idcg else None
    return {'pooled_recall@4':recall,'mrr@10':reciprocal,'ndcg@4':ndcg,'positive_judgments_in_pool':len(positives)}


def evaluate(repo:Path,idxpath:Path,outdir:Path,csvpath:Path):
    cfg,_,pins=s1.load_context(repo)
    idx=bm25.load_index(repo,idxpath)
    run=json.loads((outdir/'runs.json').read_text(encoding='utf-8'))
    qpath=repo/QUERY_REL
    if run['canonical_index_sha256']!=h(idxpath.read_bytes()) or run['canonical_source_sha256']!=idx['input_file_sha256']:
        raise ValueError('Index or corpus mismatch since pool preparation')
    if run['query_file_sha256']!=h(qpath.read_bytes()) or run['config_sha256']!=pins['s1_v02_config_sha256']:
        raise ValueError('Queries or configuration modified since pool preparation')
    byq={q['id']:q for q in run['queries']}
    seen=set();judgments={qid:{} for qid in byq}
    with csvpath.open(newline='',encoding='utf-8') as f:
        for row in csv.DictReader(f):
            qid,pid=row['query_id'],row['passage_id']
            if qid not in byq or pid not in byq[qid]['pool_ids'] or (qid,pid) in seen:
                raise ValueError('Unexpected or duplicate (query,passage) judgment: '+qid+'/'+pid)
            seen.add((qid,pid))
            g=row['relevance_0_1_2'].strip()
            if g not in ('0','1','2'):
                raise ValueError('Missing/invalid HUMAN relevance 0/1/2 for: '+qid+'/'+pid)
            # Ensure source passage and human-viewed text have not been changed.
            doc=next((d for d in idx['documents'] if d['passage_id']==pid),None)
            if doc is None or row['text_sha256']!=doc['text_sha256'] or row['full_canonical_passage']!=doc['text']:
                raise ValueError('Relevance source changed or mismatched: '+pid)
            judgments[qid][pid]=int(g)
    for qid,q in byq.items():
        if set(q['pool_ids'])!=set(judgments[qid]):
            raise ValueError('Incomplete human judgments for query '+qid)
        for arm,ranked in q['ranks'].items():
            if set(ranked)-set(judgments[qid]):
                raise ValueError('Incomplete graded pool covers ranking: '+qid+'/'+arm)
    out={'evaluation_scope':'DEVELOPMENT_POOLED_NOT_POPULATION_RECALL','qrels_file_sha256':h(csvpath.read_bytes()),
         'run_file_sha256':h((outdir/'runs.json').read_bytes()),'metrics':{},'per_query':{}}
    for arm in ARMS:
        qs=[]
        for qid,q in byq.items():
            m=metrics(q['ranks'][arm],judgments[qid])
            out['per_query'].setdefault(qid,{})[arm]=m
            qs.append(m)
        out['metrics'][arm]={key:statistics.mean(vals) if vals else None for key in ('pooled_recall@4','mrr@10','ndcg@4')
            for vals in [[m[key] for m in qs if m[key] is not None]]}
        # latency measurements omit one-time model download / load.
        lat=[q['latency_seconds']['bm25_v01' if arm=='bm25_v01' else 'pool_bm25'] +
            (q['latency_seconds']['crossencoder'] if arm=='bm25_reranked_v02' else 0)
            for q in byq.values()]
        out['metrics'][arm]['mean_retrieval_seconds_excluding_model_load']=statistics.mean(lat)
    out['limitations']=['Not held out; judgments drawn from a pooled candidate set, so Recall is pool-relative',
                         'No relevant passage in pool => positive-relevance metrics undefined for that query',
                         'Reranking does not establish claim-level philosophical faithfulness',
                         'Time excludes model download and initial loading; small dev sample no significance claim']
    dest=outdir/'comparison.json'
    if dest.exists():raise FileExistsError('Refusing to overwrite comparison result')
    dest.write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({'metrics':out['metrics'],'status':'EVALUATED_WITH_COMPLETE_HUMAN_QRELS'},indent=2))
    print('Comparison:',dest)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['prepare-pool','evaluate'])
    p.add_argument('--repo-root',default='.')
    p.add_argument('--index-path',default=bm25.INDEX_REL)
    p.add_argument('--out-dir',default=BASE)
    p.add_argument('--judgments-file',default=None)
    a=p.parse_args()
    repo=Path(a.repo_root).resolve()
    idx=Path(a.index_path);idx=idx if idx.is_absolute() else repo/idx
    out=Path(a.out_dir);out=out if out.is_absolute() else repo/out
    try:
        if a.command=='prepare-pool':prepare(repo,idx,out)
        elif a.command=='evaluate':
            qp=Path(a.judgments_file) if a.judgments_file else out/'blind_qrels_TO_FILL.csv'
            evaluate(repo,idx,out,qp)
    except (OSError,ValueError,RuntimeError,KeyError,ImportError) as exc:
        print('S1 DEVELOPMENT BENCHMARK BLOCKED:',exc,file=sys.stderr);sys.exit(2)

if __name__=='__main__': main()
