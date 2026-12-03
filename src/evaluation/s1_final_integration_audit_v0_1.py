#!/usr/bin/env python3
"""Read-only final S1 source-coverage and canonical citation audit.

Nothing is rebuilt or mutated. Integrity failures block signoff. Runtime
speaker/claim inference is NOT claimed from mechanical citation checks.
"""
from __future__ import annotations
import argparse
import collections
import csv
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

CANONICAL_REL = 'data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl'
INDEX_DEFAULT = 'results/s1/v0_1/index/canonical_bm25_v0_1.json'
COMPARISON_REL = 'results/s1/v0_2/controlled_dev_eval_approved_v0_1'
EXPECTED_CANONICAL = '1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021'
REQUIRED_WORKS = ('Crito', 'Apology')
EVIDENCE_MARKER = re.compile(r'\[E(\d+)\]')
STEPHANUS_LIKE = re.compile(r'(?<![A-Za-z\d])\d{3}[a-e](?![A-Za-z\d])',re.I)


def sha_bytes(b: bytes): return hashlib.sha256(b).hexdigest()
def sha_file(p: Path):return sha_bytes(p.read_bytes())
def write_report(path:Path, data:dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():raise FileExistsError(f'Refusing to overwrite existing report: {path}')
    path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('REPORT:',path)

def validate_path(root:Path, p:str):
    path=Path(p)
    return path if path.is_absolute() else root/path

def load_index(root:Path, path_arg:str):
    p=validate_path(root,path_arg)
    if not p.exists():
        candidates=sorted((root/'results/s1/v0_1/index').glob('*.json'))
        if len(candidates)!=1:
            raise FileNotFoundError(f'Index not found: {p}. Candidate paths: {candidates}; pass --index-file explicitly')
        p=candidates[0]
    d=json.loads(p.read_text(encoding='utf-8'))
    docs=d.get('documents')
    if not isinstance(docs,list) or not docs:
        raise ValueError(f'No documents array in canonical BM25 index {p}')
    if len(docs)!=3466:
        raise ValueError(f'Expected 3466 indexed passages, got {len(docs)}')
    ids=[x.get('passage_id') for x in docs]
    if any(not isinstance(x,str) or not x for x in ids) or len(set(ids))!=len(ids):
        raise ValueError('Invalid/duplicate passage IDs in index')
    for x in docs:
        if not isinstance(x.get('text'),str):
            raise ValueError(f'Index document missing full text: {x.get("passage_id")}')
        if sha_bytes(x['text'].encode())!=x.get('text_sha256'):
            raise ValueError(f'Indexed source hash mismatch: {x["passage_id"]}')
    canonical=root/CANONICAL_REL
    if not canonical.exists():raise FileNotFoundError(f'Canonical batch file missing: {canonical}')
    actual=sha_file(canonical)
    if actual!=EXPECTED_CANONICAL:raise ValueError(f'Canonical source SHA mismatch: {actual}')
    if d.get('input_file_sha256')!=actual:
        raise ValueError(f'Index input hash mismatch: {d.get("input_file_sha256")} != {actual}')
    return p,d,docs,canonical

def work_of(doc:dict):return str(doc.get('work') or '').strip().casefold()
def canonical_docs(root:Path):
    p=root/CANONICAL_REL
    result=[]
    for i,line in enumerate(p.read_text(encoding='utf-8').splitlines(),1):
        if not line.strip():continue
        try: row=json.loads(line)
        except json.JSONDecodeError as exc:raise ValueError(f'Canonical batch line {i} invalid: {exc}')
        passages=row.get('passages')
        if not isinstance(passages,list):raise ValueError(f'Canonical batch line {i} missing passages')
        for obj in passages:
            if not isinstance(obj,dict):raise ValueError('Canonical passage is not an object')
            result.append({'passage_id':obj.get('passage_id'),'work':obj.get('work') or row.get('work'),
                           'text':obj.get('text')})
    return result

def ids_from(res:dict,key:str):
    items=res.get(key)
    if not isinstance(items,list):return []
    return [x.get('passage_id') if isinstance(x,dict) else x for x in items]

def coverage(root:Path,indexarg:str,out:str):
    ip,index,docs,cp=load_index(root,indexarg)
    byid={d['passage_id']:d for d in docs}
    canon=canonical_docs(root)
    works={}
    failed=False
    for name,qid in [('Crito','dev_r06'),('Apology','dev_r07')]:
        c=[x for x in canon if work_of(x)==name.casefold()]
        ind=[x for x in docs if work_of(x)==name.casefold()]
        cids={x['passage_id'] for x in c}
        iids={x['passage_id'] for x in ind}
        different=[]
        for r in c:
            match=byid.get(r['passage_id'])
            if match is not None and match['text']!=r['text']:
                different.append(r['passage_id'])
        raw=root/COMPARISON_REL/f'{qid}_raw_s1_v02_search.json'
        rankings={}
        if raw.exists():
            res=json.loads(raw.read_text(encoding='utf-8'))
            if res.get('canonical_source_sha256')!=EXPECTED_CANONICAL:
                raise ValueError(f'Stale retrieval output for {qid}; source hash mismatch')
            rankings={
                'original_bm25_top4': ids_from(res,'v01')[:4],
                'expanded_bm25_top4': ids_from(res,'pool_only')[:4],
                'reranked_top4': ids_from(res,'reranked')[:4],
                'candidate_pool20': ids_from(res,'candidate_pool_passage_ids'),
            }
        found={k:[pid for pid in v if pid in iids] for k,v in rankings.items()}
        if not c:
            finding='ABSENT_FROM_CANONICAL_BATCHES'
        elif not ind:
            finding='PRESENT_IN_CANONICAL_MISSING_FROM_INDEX'
        elif cids-iids or different:
            finding='INDEX_INCOMPLETE_OR_MISMATCHED'
        elif not rankings:
            finding='INDEXED__QUERY_RETRIEVAL_NOT_VERIFIED'
        elif not found['candidate_pool20']:
            finding='INDEXED__MISSING_FROM_BM25_CANDIDATE_POOL20'
        elif not found['expanded_bm25_top4']:
            finding='INDEXED__RETRIEVED_IN_POOL20_BUT_NOT_TOP4'
        else:
            finding='INDEXED__PRESENT_IN_EXPANDED_BM25_TOP4'
        if finding in ('ABSENT_FROM_CANONICAL_BATCHES','PRESENT_IN_CANONICAL_MISSING_FROM_INDEX','INDEX_INCOMPLETE_OR_MISMATCHED'):
            failed=True
        works[name]={
            'finding':finding,'canonical_passage_count':len(c),'index_passage_count':len(ind),
            'canonical_missing_from_index_count':len(cids-iids),
            'canonical_missing_example_ids':sorted(cids-iids)[:5],
            'text_mismatch_example_ids':different[:5],
            'example_indexed_passage_ids':sorted(iids)[:6],
            'query_id':qid,'ranking_evidence_file':str(raw.relative_to(root)) if raw.exists() else None,
            'ranking_hit_counts':{k:len(v) for k,v in found.items()},
            'ranking_work_ids':found,
        }
        print(name+':',finding, f'canonical={len(c)} index={len(ind)} pool20={len(found.get("candidate_pool20",[]))} top4={len(found.get("expanded_bm25_top4",[]))}')
    result={'audit':'S1_FINAL_INDEX_COVERAGE_V0_1','created_utc':datetime.now(timezone.utc).isoformat(),
            'status':'BLOCKED_SOURCE_COVERAGE' if failed else ('PASS_INDEX_COVERAGE_AND_CANDIDATE_DIAGNOSTIC' if all(w['ranking_evidence_file'] for w in works.values()) else 'PASS_INDEX_COVERAGE_QUERY_DIAGNOSTIC_PENDING'),
            'index_file':str(ip.relative_to(root)) if ip.is_relative_to(root) else str(ip),
            'index_sha256':sha_file(ip),'canonical_file':CANONICAL_REL,
            'canonical_sha256':sha_file(cp),'total_indexed_passages':len(docs),
            'works':works,'index_was_modified':False}
    write_report(validate_path(root,out),result)
    print('RESULT:',result['status'])
    return int(failed)

def speaker_of(doc):
    sp=doc.get('explicit_speaker') or doc.get('speaker') or {}
    if isinstance(sp,dict):
        return {'status':sp.get('status'),'label':sp.get('label')}
    return {'status':None,'label':None}

def trace(root:Path,indexarg:str,tracearg:str,out:str):
    ip,index,docs,cp=load_index(root,indexarg)
    byid={d['passage_id']:d for d in docs}
    tp=validate_path(root,tracearg)
    events=[json.loads(line) for line in tp.read_text(encoding='utf-8').splitlines() if line.strip()]
    header=next((e for e in events if e.get('event') in ('s1_session_start','session_start')),None)
    turns=[e for e in events if e.get('event')=='turn']
    if not header or not turns:
        raise ValueError('Expected real S1 JSONL transcript with session header and turn events')
    if header.get('canonical_input_sha256')!=EXPECTED_CANONICAL:
        raise ValueError('Transcript canonical source hash mismatch')
    checks=[];manual=[];problems=[]
    for turn in turns:
        ti=turn.get('turn_index')
        hits=turn.get('retrieved_passages')
        if not isinstance(hits,list) or len(hits)<1:problems.append(f'turn {ti}: no retrieved passages');continue
        for n,hit in enumerate(hits,1):
            pid=hit.get('passage_id');src=byid.get(pid)
            if not src:problems.append(f'turn {ti}: unknown canonical passage ID {pid}');continue
            a=hit.get('start_char');b=hit.get('end_char')
            if not isinstance(a,int) or not isinstance(b,int) or not (0<=a<b<=len(src['text'])):
                problems.append(f'turn {ti}: invalid char offsets for {pid}');continue
            excerpt=src['text'][a:b]
            if excerpt!=hit.get('excerpt'):
                problems.append(f'turn {ti}: citation excerpt not exact for {pid}')
            if src.get('text_sha256')!=hit.get('text_sha256'):
                problems.append(f'turn {ti}: source text hash does not match for {pid}')
            if src.get('source_id')!=hit.get('source_id') or src.get('work')!=hit.get('work'):
                problems.append(f'turn {ti}: source identity/work mismatch for {pid}')
            expected=speaker_of(src);reported=hit.get('speaker') or {}
            if (reported.get('label'),reported.get('status'))!=(expected.get('label'),expected.get('status')):
                problems.append(f'turn {ti}: speaker metadata mismatch for {pid}: {reported} vs {expected}')
            checks.append({'turn_index':ti,'passage_id':pid,'work':src.get('work'),
                           'speaker_label':expected.get('label'),'speaker_status':expected.get('status'),
                           'source_verified':excerpt==hit.get('excerpt')})
        answer=turn.get('accepted_answer')
        if not isinstance(answer,str):problems.append(f'turn {ti}: no accepted_answer');continue
        citations=sorted(set(int(x) for x in EVIDENCE_MARKER.findall(answer)))
        if not citations:problems.append(f'turn {ti}: accepted answer has no [E#] citations')
        for i in citations:
            if i<1 or i>len(hits):problems.append(f'turn {ti}: citation [E{i}] not in retrieved passages')
        actual=turn.get('verified_citation_indices')
        if not isinstance(actual,list) or set(citations)!=set(actual):
            problems.append(f'turn {ti}: verified citation indices differ from answer citations')
        if turn.get('citation_validation')!='PASS_MECHANICAL_CITATION_CHECKS_ONLY':
            problems.append(f'turn {ti}: citation validator did not return the expected PASS state')
        if STEPHANUS_LIKE.search(answer) or re.search(r'\bStephanus\b',answer,re.I):
            problems.append(f'turn {ti}: unverified Stephanus-style reference in answer')
        for mark in citations:
            if 1<=mark<=len(hits):
                hit=hits[mark-1]
                for m in re.finditer(r'\[E'+str(mark)+r'\]',answer):
                    segment=answer[max(0,m.start()-260):min(len(answer),m.end()+75)].replace('\n',' ')
                    manual.append({'turn_index':ti,'citation_marker':f'[E{mark}]',
                                   'passage_id':hit['passage_id'],'work':hit.get('work'),
                                   'canonical_speaker_label':(hit.get('speaker') or {}).get('label'),
                                   'speaker_status':(hit.get('speaker') or {}).get('status'),
                                   'answer_context':segment,'attribution_accuracy_YES_NO_UNCLEAR':'',
                                   'claim_supported_YES_NO_QUALIFIED':'','reviewer_notes':''})
    mode=(header.get('configuration') or {}).get('retriever')
    # Do not interpret v0.1 original BM25 or reranking as expanded-BM25-only.
    if not isinstance(mode,str) or not ('BM25' in mode.upper() and any(s in mode.upper() for s in ('EXPAND','POOL20','UNCAPPED')) and not any(s in mode.upper() for s in ('MINILM','RERANK','CROSSENCODER'))):
        problems.append(f'Unverified expanded-BM25-only runtime mode {mode!r}. A source-specific mode or a verified explicit runtime override is required')
    trace_report={'audit':'S1_FINAL_TRACE_AUDIT_V0_1','created_utc':datetime.now(timezone.utc).isoformat(),
                  'status':'PASS_MECHANICAL_AND_MODE__HUMAN_CLAIM_REVIEW_PENDING' if not problems else 'BLOCKED',
                  'trace_file':str(tp),'trace_sha256':sha_file(tp),'canonical_sha256':sha_file(cp),
                  'index_sha256':sha_file(ip),'runtime_mode':mode,'total_turns':len(turns),
                  'checked_passages':len(checks),'citation_review_rows':len(manual),
                  'problems':problems,'checks':checks,
                  'limitations':['Mechanical speaker metadata and exact excerpt validation is not semantic speaker/claim attribution correctness.',
                                'Human review of cited propositions and uncertain/indirect dialogue attribution remains necessary.',
                                'Internal passage IDs only; no independently verified Stephanus alignment.']}
    outp=validate_path(root,out)
    write_report(outp,trace_report)
    reviewp=outp.with_name(outp.stem+'_claim_attribution_review.csv')
    if reviewp.exists():raise FileExistsError('Refusing overwrite of existing review CSV')
    with reviewp.open('w',newline='',encoding='utf-8') as f:
        fields=['turn_index','citation_marker','passage_id','work','canonical_speaker_label','speaker_status','answer_context','attribution_accuracy_YES_NO_UNCLEAR','claim_supported_YES_NO_QUALIFIED','reviewer_notes']
        wr=csv.DictWriter(f,fieldnames=fields);wr.writeheader();wr.writerows(manual)
    print('HUMAN REVIEW:',reviewp)
    print('RESULT:',trace_report['status'])
    for problem in problems:print('BLOCKER:',problem)
    return int(bool(problems))

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['coverage','audit-trace'])
    p.add_argument('--repo-root',default='.')
    p.add_argument('--index-file',default=INDEX_DEFAULT)
    p.add_argument('--trace-file',help='S1 chat saved JSONL (for audit-trace)')
    p.add_argument('--out-file',help='Versioned report path; refuses to overwrite')
    args=p.parse_args(argv)
    root=Path(args.repo_root).resolve()
    out=args.out_file or ('results/s1/final_integration_v0_1/coverage_v0_1.json' if args.command=='coverage' else 'results/s1/final_integration_v0_1/trace_audit_v0_1.json')
    if args.command=='coverage':return coverage(root,args.index_file,out)
    if not args.trace_file:p.error('audit-trace requires --trace-file')
    return trace(root,args.index_file,args.trace_file,out)

if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print(f'S1 FINAL AUDIT BLOCKED: {type(exc).__name__}: {exc}',file=sys.stderr)
        sys.exit(2)
