#!/usr/bin/env python3
"""Complete a frozen original-expanded-BM25 passage-review queue using existing SOL index.

No retrieval, indexing, inference, model, tokenizer, download, or ranking call.
Fail closed on source fingerprint, passage byte mismatch, and output overwrite.
"""
from __future__ import annotations

import argparse, csv, hashlib, json, sys, os, tempfile
from collections import Counter
from pathlib import Path

EXPECTED_CORPUS_SHA256 = '1954d485366b3015972b202ce9e4e3422727fc5d80e3709cf27e4e10618a3f3a'
EXPECTED_DOC_COUNT = 3566
HERE = Path('results/s1/source_aware_phase1_v0_1/comparison_original_bm25_v0_1')
SOURCE_FILE = 'original_expanded_bm25_top4_REVIEW_QUEUE_v0_1.csv'
RESULT_FILE = 'original_expanded_bm25_top4_CANONICAL_TEXT_READY_v0_1.csv'

def sha_bytes(raw:bytes)->str:return hashlib.sha256(raw).hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',type=Path,default=Path('.'))
    p.add_argument('--input-queue',type=Path,default=HERE/SOURCE_FILE)
    p.add_argument('--out-file',type=Path,default=HERE/RESULT_FILE)
    p.add_argument('--index-file',type=Path,help='Existing 3566-passage expanded S1 BM25 index JSON; no new indexing')
    p.add_argument('--list-candidates',action='store_true',help='Print existing candidate index JSON paths and exit')
    args=p.parse_args(); repo=args.repo_root.expanduser().resolve()
    def resolve(path):return path if path.is_absolute() else repo/path
    inp=resolve(args.input_queue); out=resolve(args.out_file)
    if not inp.is_file():raise FileNotFoundError('Input review queue missing: '+str(inp))
    # Only files with index-like names are searched. No file creation or regeneration.
    if args.index_file:
        candidates=[resolve(args.index_file)]
    else:
        candidates=sorted({x for base in [repo/'results/s1',repo/'data/corpus_structure'] if base.exists()
                            for x in base.rglob('*.json') if 'index' in x.name.lower() or 'bm25' in x.name.lower()})
    valid=[]; seen=[]
    for path in candidates:
        try:
            # Index sizes in this project are manageable (~few MB), and only existing JSON read.
            obj=json.loads(path.read_text(encoding='utf-8'))
            documents=obj.get('documents') or []
            sha=obj.get('input_file_sha256') or obj.get('canonical_source_sha256') or obj.get('corpus_sha256') or obj.get('source_sha256')
            if len(documents)==EXPECTED_DOC_COUNT:
                seen.append((str(path),sha))
                if sha==EXPECTED_CORPUS_SHA256:valid.append((path,obj))
        except (UnicodeError, OSError, json.JSONDecodeError, AttributeError):
            continue
    if args.list_candidates:
        print('Existing indices with 3566 documents (path, source SHA):')
        for x in seen:print(*x)
        print('Pinned fingerprint matches:',len(valid))
        return 0
    if len(valid)!=1:
        print('INDEX SELECTION BLOCKED: expected exactly one matching existing index, found',len(valid),file=sys.stderr)
        for path,fingerprint in seen:print('  '+path+' source_SHA='+str(fingerprint),file=sys.stderr)
        print('Pass --index-file PATH if multiple candidates exist. No new index should be built.',file=sys.stderr)
        return 2
    new_out=out.with_name('original_expanded_bm25_NEW_PAIRS_CANONICAL_TEXT_READY_v0_1.csv')
    report_path=out.with_suffix('.provenance.json')
    for output in (out,new_out,report_path):
        if output.exists():
            raise FileExistsError('Refusing to overwrite an existing review artifact: '+str(output))
    ip,index=valid[0]; docs=index['documents']
    if index.get('passage_count',EXPECTED_DOC_COUNT)!=EXPECTED_DOC_COUNT:
        raise ValueError('Index passage_count disagrees with pinned expanded corpus')
    for doc in docs:
        if not isinstance(doc,dict) or not isinstance(doc.get('text'),str):
            raise ValueError('Invalid document in canonical index')
        if sha_bytes(doc['text'].encode('utf-8')) != doc.get('text_sha256'):
            raise ValueError('Indexed passage bytes do not match their hashes: '+str(doc.get('passage_id')))
    source_path=index.get('input_path')
    source_file_integrity='NOT_CHECKED_NO_RESOLVABLE_INDEX_INPUT_PATH'
    if isinstance(source_path,str) and source_path:
        source_file=resolve(Path(source_path))
        if source_file.is_file():
            if sha_bytes(source_file.read_bytes()) != EXPECTED_CORPUS_SHA256:
                raise ValueError('Existing canonical source file bytes disagree with pinned source hash: '+str(source_file))
            source_file_integrity='PASS_EXISTING_SOURCE_FILE_SHA256'
        else:
            source_file_integrity='SOURCE_PATH_UNAVAILABLE__INDEX_METADATA_ONLY'

    if len({doc.get('passage_id') for doc in docs})!=EXPECTED_DOC_COUNT:raise ValueError('Duplicate or missing passage IDs')
    byid={doc['passage_id']:doc for doc in docs}
    with inp.open(encoding='utf-8-sig',newline='') as fh:
        rdr=csv.DictReader(fh);heads=list(rdr.fieldnames or []);rows=list(rdr)
    if len(rows)!=156 or len({(x['query_id'],x['passage_id']) for x in rows})!=156:
        raise ValueError('Unexpected original BM25 queue structure')
    transferred=0; filled=0; already=0
    for row in rows:
        pid=row['passage_id']; doc=byid.get(pid)
        if doc is None:raise ValueError('Missing canonical document: '+pid)
        text=doc.get('text')
        if not isinstance(text,str) or not text:raise ValueError('Missing index text: '+pid)
        canonical_sha=sha_bytes(text.encode('utf-8'))
        if canonical_sha!=doc.get('text_sha256'):raise ValueError('Index text hash discrepancy: '+pid)
        source_id=doc.get('source_id')
        if not pid.startswith(str(source_id)+'__p'):
            raise ValueError('Source ID disagrees with passage ID: '+pid)
        sp=doc.get('explicit_speaker') or doc.get('speaker') or {}
        if not isinstance(sp,dict):raise ValueError('Invalid speaker metadata for '+pid)
        status=sp.get('status') or 'UNVERIFIED_OR_MULTIPLE'
        label=sp.get('label')
        if status=='EXPLICIT_PASSAGE_LABEL' and label:
            speaker_str=status+':'+str(label)
        elif status=='UNVERIFIED_OR_MULTIPLE':
            speaker_str='UNVERIFIED_OR_MULTIPLE'
        else:
            speaker_str=status+((':'+str(label)) if label else '')
        # Existing CSV stores speaker_status in compact form; preserve only if exact,
        # otherwise require manual check (no inferred attribution).
        csv_speaker=(row.get('speaker_status') or '').strip()
        if row['canonical_full_text']:
            if row['canonical_full_text']!=text or row.get('canonical_text_sha256')!=canonical_sha:
                raise ValueError('Pre-existing review text differs from index: '+pid)
            if row['work']!=doc.get('work'):
                raise ValueError('Pre-existing work metadata differs from index: '+pid)
            if csv_speaker and csv_speaker not in (status,speaker_str):
                raise ValueError('Pre-existing speaker metadata differs from index: '+pid+' '+csv_speaker+' != '+speaker_str)
            already+=1
        else:
            row['canonical_full_text']=text
            row['work']=str(doc['work'])
            row['speaker_status']=speaker_str
            row['canonical_text_sha256']=canonical_sha
            row['text_provenance']='PINNED_EXPANDED_BM25_INDEX_EXISTING_SNAPSHOT'
            filled+=1
        if row['transfer_provenance']=='EXACT_QUESTION_AND_PASSAGE_ID':transferred+=1
    if any(not r['canonical_full_text'] for r in rows):
        raise ValueError('Hydration incomplete; fail closed')
    out.parent.mkdir(parents=True,exist_ok=True)
    # Stage both CSVs; do not publish a partially generated result on a parsing error.
    staged=[]
    def stage_csv(target, data):
        fd,tmp=tempfile.mkstemp(dir=out.parent,prefix='.s1_hydration_stage_',suffix='.csv')
        os.close(fd)
        temp=Path(tmp)
        with temp.open('w',encoding='utf-8',newline='') as fh:
            w=csv.DictWriter(fh,fieldnames=heads,lineterminator='\n')
            w.writeheader();w.writerows(data)
        staged.append((temp,target))
        return temp
    try:
        full_tmp=stage_csv(out,rows)
        new_tmp=stage_csv(new_out,[r for r in rows if r['transfer_provenance']=='NEW_QUESTION_PASSAGE_PAIR'])
        summary={
            'status':'PASS_156_ROWS_HYDRATED_NO_RETRIEVAL_RERUN',
            'index_path':str(ip),'index_sha256':sha_bytes(ip.read_bytes()),
            'corpus_sha256':EXPECTED_CORPUS_SHA256,'index_doc_count':EXPECTED_DOC_COUNT,
            'queue_sha256':sha_bytes(inp.read_bytes()),'full_review_sha256':sha_bytes(full_tmp.read_bytes()),
            'new_pairs_ready_file':str(new_out),'new_pairs_ready_sha256':sha_bytes(new_tmp.read_bytes()),
            'total_rows':len(rows),'text_already_present':already,'newly_filled_canonical_texts':filled,
            'pairwise_judgments_transferred_unchanged':transferred,'ungraded_new_pairs':sum(r['transfer_provenance']=='NEW_QUESTION_PASSAGE_PAIR' for r in rows),
            'human_statuses':dict(Counter(r['review_status'] for r in rows)),
            'no_retrieval_rerun':True,'no_model_inference':True,'no_index_modified':True,
            'canonical_source_file_integrity':source_file_integrity,
            'limitation':'Grades remain calibrated preliminary unless individually human verified; new pairs remain ungraded.'}
        fd,temp_report=tempfile.mkstemp(dir=out.parent,prefix='.s1_hydration_stage_',suffix='.json')
        os.close(fd)
        staged.append((Path(temp_report),report_path))
        Path(temp_report).write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
        for temporary,destination in staged:
            # Exclusive hard-link: publish only if destination does not already exist.
            os.link(temporary,destination)
    finally:
        for temporary,_ in staged:
            temporary.unlink(missing_ok=True)
    print(json.dumps(summary,indent=2))
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except (FileNotFoundError,FileExistsError,ValueError,OSError) as e:
        print('ORIGINAL BM25 LABEL HYDRATION BLOCKED:',e,file=sys.stderr)
        sys.exit(2)
