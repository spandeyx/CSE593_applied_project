#!/usr/bin/env python3
"""Version-scoped S1 Crito index/search and live conversation citation auditor.

Mechanical source/citation correctness is not philosophical entailment or
speaker attribution correctness. The original 3466-passage S1 auditor is untouched.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'corpus_structure'))
import s1_crito_canonical_expansion_v0_1 as expansion

MARKER=re.compile(r'\[E(\d+)\]')
STEPHANUS=re.compile(r'(?<![A-Za-z\d])\d{3}[a-e](?![A-Za-z\d])|\bStephanus\b',re.I)
MODE='BM25_POOL20_EXPANDED_ONLY_V0_1'

def sha(path:Path)->str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save_new(path:Path,report:dict):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():raise FileExistsError('Refusing to overwrite audit report: '+str(path))
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')

def safe_path(repo:Path,s:str)->Path:
    p=Path(s);return p if p.is_absolute() else repo/p

def source_coverage(repo:Path):
    idx=expansion.load_versioned_index(repo)
    cr=[d for d in idx['documents'] if d['source_id']==expansion.SOURCE_ID]
    ap=[d for d in idx['documents'] if d['work']=='Apology']
    if len(cr)!=100 or len(ap)!=75:raise ValueError('Expected Crito=100 and Apology=75 indexed passages')
    sys.path.insert(0,str(repo/'src/retrieval'))
    rmod=expansion.load_py(repo/'src/retrieval/s1_bm25_reranker_v0_2.py','s1_audit_expanded_pool')
    q={
     'crito': 'In Crito, why does Socrates consider the opinion of the many inferior to the judgment of the wise?',
     'apology': 'In Apology, what does Socrates claim about knowing that he has no wisdom?'
    }
    checks={}
    for name,query in q.items():
        hits=rmod.candidate_pool(idx,query,candidate_k=20)
        wanted=expansion.SOURCE_ID if name=='crito' else 'plato_apology_jowett_gutenberg_1656'
        matching=[h for h in hits if h['source_id']==wanted]
        checks['Crito' if name=='crito' else 'Apology']={
          'question':query,'source_id':wanted,'in_candidate_pool20':len(matching),
          'in_top4':sum(h['source_id']==wanted for h in hits[:4]),
          'top4_passage_ids':[h['passage_id'] for h in hits[:4]],
          'matched_candidate_passage_ids':[h['passage_id'] for h in matching]}
    ok=checks['Crito']['in_top4']>0
    return {'audit':'S1_CRITO_EXPANSION_COVERAGE_V0_1',
     'status':'PASS_CRITO_SOURCE_AND_BM25_RETRIEVAL' if ok else 'REVIEW_CRITO_RETRIEVAL',
     'corpus_version':expansion.VERSION,'total_passages':3566,'crito_canonical_passages':len(cr),
     'apology_canonical_passages':len(ap),'corpus_sha256':idx['input_file_sha256'],
     'index_sha256':sha(repo/expansion.INDEX_REL),'queries':checks,
     'note':'Candidate results from BM25 only. Apology candidate miss remains separate diagnostic, not an indexing defect.'}

def audit_trace(repo:Path,tracefile:Path):
    idx=expansion.load_versioned_index(repo)
    docs={d['passage_id']:d for d in idx['documents']}
    events=[json.loads(s) for s in tracefile.read_text(encoding='utf-8').splitlines() if s.strip()]
    header=next((e for e in events if e.get('event')=='s1_session_start'),None)
    turns=[e for e in events if e.get('event')=='turn']
    if not header or not turns:raise ValueError('Expected real S1 session header and nonempty turn records')
    problems=[];checks=[];review=[]
    mode=(header.get('configuration') or {}).get('retriever')
    if mode!=MODE:problems.append(f'Wrong runtime retriever: {mode}')
    if header.get('corpus_expansion_version')!=expansion.VERSION:
        problems.append('Missing/incorrect expanded corpus version in header')
    if (header.get('configuration') or {}).get('corpus_expansion_version')!=expansion.VERSION:
        problems.append('Wrong expanded corpus version in effective configuration')
    if header.get('canonical_input_sha256')!=idx['input_file_sha256']:
        problems.append('Transcript source fingerprint mismatch')
    if header.get('canonical_index_sha256')!=sha(repo/expansion.INDEX_REL):
        problems.append('Transcript BM25 index fingerprint mismatch')
    for turn in turns:
        number=turn.get('turn_index');hits=turn.get('retrieved_passages')
        if turn.get('retriever')!=MODE or turn.get('crossencoder_called') is not False:
            problems.append(f'Turn {number}: not confirmed expanded BM25-only')
        if not isinstance(hits,list) or not hits or len(hits)>4:
            problems.append(f'Turn {number}: no/too many retrieved passages');continue
        hit_ids=[h.get('passage_id') for h in hits]
        if turn.get('bm25_pool_top4_passage_ids')!=hit_ids:
            problems.append(f'Turn {number}: selected hit IDs differ from BM25 top4')
        cand=turn.get('bm25_candidate_pool_passage_ids')
        if not isinstance(cand,list) or cand[:len(hits)]!=hit_ids or len(cand)>20:
            problems.append(f'Turn {number}: candidate pool is not consistent with selected top4')
        for j,h in enumerate(hits,1):
            pid=h.get('passage_id');d=docs.get(pid)
            if d is None:
                problems.append(f'Turn {number}: unknown canonical ID {pid}');continue
            a,b=h.get('start_char'),h.get('end_char')
            if not isinstance(a,int) or not isinstance(b,int) or not (0<=a<b<=len(d['text'])):
                problems.append(f'Turn {number}: invalid excerpt offsets for {pid}');continue
            exact=d['text'][a:b]==h.get('excerpt')
            source_ok=(h.get('source_id'),h.get('work'),h.get('text_sha256'))==(d['source_id'],d['work'],d['text_sha256'])
            speaker_ok=h.get('speaker')==d['explicit_speaker']
            if not exact or not source_ok or not speaker_ok:
                problems.append(f'Turn {number}: source, text, offsets or speaker inconsistent for {pid}')
            checks.append({'turn_index':number,'citation_marker':f'[E{j}]','passage_id':pid,
                           'source_exact':exact,'speaker_metadata_exact':speaker_ok,
                           'work':d['work'],'speaker':d['explicit_speaker']})
        answer=turn.get('accepted_answer')
        if not isinstance(answer,str) or not answer.strip():
            problems.append(f'Turn {number}: no accepted answer');continue
        marks=sorted(set(int(x) for x in MARKER.findall(answer)))
        if not marks or any(n<1 or n>len(hits) for n in marks):
            problems.append(f'Turn {number}: missing or invalid [E#] citations')
        if sorted(turn.get('verified_citation_indices') or [])!=marks:
            problems.append(f'Turn {number}: model citation validator indexes mismatch')
        if turn.get('citation_validation')!='PASS_MECHANICAL_CITATION_CHECKS_ONLY':
            problems.append(f'Turn {number}: original citation validator did not pass')
        if STEPHANUS.search(answer):problems.append(f'Turn {number}: fabricated/unverified Stephanus-like reference')
        for n in marks:
            if 1<=n<=len(hits):
                h=hits[n-1]
                for m in re.finditer(r'\[E'+str(n)+r'\]',answer):
                    review.append({'turn_index':number,'citation_marker':f'[E{n}]',
                      'passage_id':h['passage_id'],'work':h['work'],
                      'canonical_speaker_label':(h.get('speaker') or {}).get('label'),
                      'speaker_status':(h.get('speaker') or {}).get('status'),
                      'answer_context':answer[max(0,m.start()-240):min(len(answer),m.end()+80)].replace('\n',' '),
                      'claim_supported_YES_NO_QUALIFIED':'',
                      'speaker_attribution_YES_NO_UNCLEAR':'','reviewer_notes':''})
    result={'audit':'S1_CRITO_EXPANDED_CHAT_TRACE_AUDIT_V0_1',
        'status':'PASS_MECHANICAL__HUMAN_CLAIM_REVIEW_PENDING' if not problems else 'BLOCKED',
        'corpus_version':expansion.VERSION, 'corpus_sha256':idx['input_file_sha256'],
        'index_sha256':sha(repo/expansion.INDEX_REL),'trace_sha256':sha(tracefile),
        'trace_file':str(tracefile),'retriever_mode':mode,
        'turns_checked':len(turns),'passages_checked':len(checks),
        'citations_for_human_review':len(review),'problems':problems,
        'checks':checks,'limitations':['Only mechanical citation/offset/speaker-label consistency is certified.',
        'Philosophical accuracy, quotation selection, and Socrates-versus-personified-Laws attribution require manual review.']}
    return result,review

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['coverage','audit-trace'])
    ap.add_argument('--repo-root',default='.')
    ap.add_argument('--trace-file')
    ap.add_argument('--out-file')
    args=ap.parse_args(argv)
    repo=Path(args.repo_root).resolve()
    try:
        if args.command=='coverage':
            out=safe_path(repo,args.out_file or 'results/s1/crito_expansion_v0_1/coverage_audit_v0_1.json')
            report=source_coverage(repo)
            save_new(out,report)
        else:
            if not args.trace_file:ap.error('--trace-file is required for audit-trace')
            trace=safe_path(repo,args.trace_file)
            out=safe_path(repo,args.out_file or 'results/s1/crito_expansion_v0_1/live_trace_audit_v0_1.json')
            report,review=audit_trace(repo,trace)
            if out.exists() or out.with_name(out.stem+'_review.csv').exists():
                raise FileExistsError('Existing audit output or review CSV; choose a new --out-file')
            save_new(out,report)
            csv_path=out.with_name(out.stem+'_review.csv')
            with csv_path.open('x',encoding='utf-8',newline='') as f:
                cols=['turn_index','citation_marker','passage_id','work','canonical_speaker_label',
                      'speaker_status','answer_context','claim_supported_YES_NO_QUALIFIED',
                      'speaker_attribution_YES_NO_UNCLEAR','reviewer_notes']
                writer=csv.DictWriter(f,fieldnames=cols);writer.writeheader();writer.writerows(review)
            print('HUMAN ATTRIBUTION REVIEW:',csv_path)
        print(json.dumps({'result':report['status'],'report':str(out),'problems':report.get('problems',[]),
                          'queries':report.get('queries',{})},ensure_ascii=False,indent=2))
        return 0 if not report.get('problems') and report['status'].startswith('PASS') else 1
    except (OSError,ValueError,RuntimeError,ImportError) as exc:
        print(f'CRITO EXPANSION AUDIT BLOCKED: {type(exc).__name__}: {exc}',file=sys.stderr)
        return 2
if __name__=='__main__':sys.exit(main())
