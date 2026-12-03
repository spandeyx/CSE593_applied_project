#!/usr/bin/env python3
"""Versioned Crito-only canonical S1 expansion. NEVER rewrites the frozen corpus/index.

Builds a new canonical batch JSONL and a new BM25 index using the original
S1 passage segmenter, pinned tokenizer and canonical BM25 implementation.
No theme labels, semantic findings, or Stephanus references are inferred.
"""
from __future__ import annotations
import argparse
import collections
import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

SOURCE_ID = 'plato_crito_jowett_gutenberg_1657'
VERSION = 'S1_CRITO_CANONICAL_EXPANSION_V0_1'
OLD_REL = 'data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl'
SOURCE_REL = f'data/sources/normalized/{SOURCE_ID}.txt'
RAW_REL = f'data/sources/raw/plato_jowett/{SOURCE_ID}.txt'
OLD_INDEX_REL = 'results/s1/v0_1/index/canonical_bm25_v0_1.json'
NEW_REL = 'data/corpus_structure/expansions/crito_gutenberg_v0_1/canonical_batches_plus_crito_v0_1.jsonl'
PASSAGES_REL = f'data/corpus_structure/expansions/crito_gutenberg_v0_1/{SOURCE_ID}_passages_v0_1.jsonl'
INDEX_REL = 'results/s1/crito_expansion_v0_1/index/canonical_bm25_plus_crito_v0_1.json'
REPORT_REL = 'results/s1/crito_expansion_v0_1/expansion_manifest_v0_1.json'
UNVERIFIED_REL = 'results/s1/crito_expansion_v0_1/unverified_speaker_review_v0_1.jsonl'
OLD_HASH = '1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021'
SOURCE_HASH = '4bfe860a921312773e382ef567f481210e38cf52303bfb3c64dd0fda0c8d6386'
RAW_HASH = '8f7e8c4cdb7ad512603f9359d5e7ce5c3aa281f7c83a07ac08c07bad90f9faae'
OLD_INDEX_HASH = '9fb0d9b1c1e87f3cb236e5f461529b3ef9a13fa2125d6cfc9f8afc3dc6e1cef9'
PINNED_CODE = {
  'src/corpus_structure/build_corpus_structure_passages.py': 'add782d828618da124d1368390b5eb338cc02adb443d4165a224715ba6d58484',
  'src/corpus_structure/build_theme_mapping_batches.py': '2ed9d31cc7c21f1b29484b6c3ad2812e4ea6e4a25a424a7fa37957f2075c1309',
  'src/retrieval/s1_canonical_bm25_v0_1.py': '23c55302246596f15c91581755befe7a77c6f147a0ca194441eceb0f7eee5408',
  'src/retrieval/s1_bm25_reranker_v0_2.py': '89d070c12ac0f6e3a00be315c275ffea5ffcbe620b249a8a8ec362a3d4181c10',
}
MAX_TOKENS = 8000

def hash_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def hash_file(path: Path) -> str:
    return hash_bytes(path.read_bytes())

def check_hash(path: Path, expected: str):
    if not path.is_file():
        raise FileNotFoundError(str(path))
    actual = hash_file(path)
    if actual != expected:
        raise ValueError(f'PIN FAILURE {path}: expected {expected}, actual {actual}')

def load_py(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    if not spec or not spec.loader:
        raise ImportError(str(path))
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m

def modules(repo: Path):
    seg = load_py(repo/'src/corpus_structure/build_corpus_structure_passages.py', 's1_original_passage_segmenter')
    batcher = load_py(repo/'src/corpus_structure/build_theme_mapping_batches.py', 's1_original_batch_builder')
    bm25 = load_py(repo/'src/retrieval/s1_canonical_bm25_v0_1.py', 's1_original_bm25')
    return seg, batcher, bm25

def preflight(repo: Path):
    for rel, expected in [(OLD_REL, OLD_HASH), (SOURCE_REL, SOURCE_HASH),
                          (RAW_REL, RAW_HASH), (OLD_INDEX_REL, OLD_INDEX_HASH), *PINNED_CODE.items()]:
        check_hash(repo/rel, expected)
    old = repo/OLD_REL
    oldidx = json.loads((repo/OLD_INDEX_REL).read_text(encoding='utf-8'))
    if oldidx.get('passage_count') != 3466 or oldidx.get('input_file_sha256') != OLD_HASH:
        raise ValueError('Old BM25 index no longer corresponds to frozen 3466-passage corpus')
    seg, batcher, bm25 = modules(repo)
    olddocs, old_batches = bm25.read_batches(old)
    if len(olddocs) != 3466 or old_batches != 24:
        raise ValueError(f'Frozen corpus shape changed: {len(olddocs)} docs, {old_batches} batches')
    if batcher.TOKENIZER_MODEL != 'Qwen/Qwen3-4B-Base' or batcher.TOKENIZER_REVISION != '906bfd4b4dc7f14ee4320094d8b41684abff8539':
        raise ValueError('Tokenizer pin changed')
    if not old.read_bytes().endswith(b'\n'):
        raise ValueError('Original corpus does not end in newline; append byte-preserving strategy must be reviewed')
    paragraphs = seg.split_paragraphs((repo/SOURCE_REL).read_text(encoding='utf-8'))
    if len(paragraphs) != 100:
        raise ValueError(f'Expected 100 source-segmented paragraphs, found {len(paragraphs)}')
    # Count only passage-internal explicit prefixes; the imagined Laws remain unattributed.
    if sum(p.startswith('SOCRATES:') for p in paragraphs) != 48 or sum(p.startswith('CRITO:') for p in paragraphs) != 47:
        raise ValueError('Gutenberg speaker prefix counts drifted')
    if any(d['passage_id'].startswith(SOURCE_ID+'__p') for d in olddocs):
        raise ValueError('Crito is already indexed; cannot append duplicate passage IDs')
    return {'status':'PREFLIGHT_PASS','original_passages':3466,'original_batches':24,
            'new_source_paragraphs':100,'new_source_explicit_socrates':48,
            'new_source_explicit_crito':47,'new_source_unverified_prefix':5,
            'source_sha256':SOURCE_HASH,'original_corpus_sha256':OLD_HASH,
            'original_index_sha256':OLD_INDEX_HASH}

def make_passages(repo: Path, seg):
    text = (repo/SOURCE_REL).read_text(encoding='utf-8')
    out=[]
    for i, para in enumerate(seg.split_paragraphs(text), 1):
        out.append({'passage_id': f'{SOURCE_ID}__p{i:05d}', 'source_id':SOURCE_ID,
                    'author':'Plato', 'work':'Crito', 'paragraph_index':i, 'text':para,
                    'text_sha256': hash_bytes(para.encode('utf-8')),
                    'source_sha256': SOURCE_HASH,'theme_status':'UNREVIEWED'})
    return out

def pack_passages(passages: list[dict], tokenizer, batcher):
    batches=[]; current=[]; total=0
    def flush():
        nonlocal total,current
        if not current:return
        idx=len(batches)+1
        joined='\n\n'.join(f"{p['passage_id']}\n{p['text']}" for p in current)
        batches.append({'batch_id':f'{SOURCE_ID}__theme_batch_{idx:03d}',
          'source_id':SOURCE_ID,'author':'Plato','work':'Crito','batch_index':idx,
          'first_passage_id':current[0]['passage_id'],
          'last_passage_id':current[-1]['passage_id'],'passage_count':len(current),
          'source_token_count':total,'max_source_tokens_policy':MAX_TOKENS,
          'tokenizer_model':batcher.TOKENIZER_MODEL,
          'tokenizer_revision':batcher.TOKENIZER_REVISION,
          'batch_sha256': hash_bytes(joined.encode('utf-8')),
          'passages':current,'semantic_status':'UNREVIEWED'})
        total=0;current=[]
    for p in passages:
        n=len(tokenizer.encode(p['text'],add_special_tokens=False))
        if n>MAX_TOKENS:
            raise ValueError(f"Oversize source passage: {p['passage_id']} = {n} tokens")
        if current and total+n>MAX_TOKENS:flush()
        current.append({k:p[k] for k in ['passage_id','paragraph_index','text','text_sha256']}
                       |{'source_token_count':n})
        total+=n
    flush()
    assert [p['passage_id'] for b in batches for p in b['passages']]==[p['passage_id'] for p in passages]
    return batches

def write_new(path:Path, data:bytes):
    path.parent.mkdir(parents=True,exist_ok=True)
    # Strict immutable output. Safe to rerun same command, never silently overwrite.
    if path.exists():
        if path.read_bytes()!=data:
            raise FileExistsError(f'Existing differing versioned artifact: {path}')
        return 'UNCHANGED_IDENTICAL'
    path.write_bytes(data)
    return 'CREATED'

def write_jsonl_new(path:Path, rows:list[dict]):
    return write_new(path, ''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows).encode('utf-8'))

def create_index(repo: Path, new_file:Path, bm25):
    docs,n_batches=bm25.read_batches(new_file)
    if len(docs)!=3566:raise ValueError(f'Expected 3566 indexed docs, found {len(docs)}')
    # The 3,466 original document records must be structurally unchanged,
    # not merely equal in passage ID/text. Corpus-level IDF may change.
    oldidx=json.loads((repo/OLD_INDEX_REL).read_text(encoding='utf-8'))
    if docs[:3466]!=oldidx['documents']:
        raise ValueError('Original 3,466 indexed document records are not identical')
    df=collections.Counter()
    for d in docs:df.update(d['term_freq'].keys())
    rel=new_file.relative_to(repo).as_posix()
    return {'version':bm25.VERSION,'input_path':rel,
       'input_file_sha256':hash_file(new_file),'batch_count':n_batches,
       'passage_count':len(docs),'avg_document_length':sum(d['length'] for d in docs)/len(docs),
       'document_frequency':dict(df),'documents':docs,
       'scorer':'BM25_k1_1.2_b_0.75_no_neural_embeddings',
       'notes':'Versioned Crito expansion. Exact same original S1 BM25 tokenization and scoring; no fabricated Stephanus or speaker authority.',
       'corpus_expansion_version':VERSION,'original_corpus_sha256':OLD_HASH}

def load_versioned_index(repo:Path, *, verify_original:bool=True):
    if verify_original:preflight(repo)
    snap=repo/NEW_REL;idx_path=repo/INDEX_REL
    if not snap.is_file() or not idx_path.is_file():raise FileNotFoundError('Expansion corpus/index not built')
    idx=json.loads(idx_path.read_text(encoding='utf-8'))
    if idx.get('version')!='s1_bm25_canonical_v0_1' or idx.get('corpus_expansion_version')!=VERSION or idx.get('input_path')!=NEW_REL:
        raise ValueError('Wrong expansion index version/path')
    if idx.get('input_file_sha256')!=hash_file(snap) or idx.get('original_corpus_sha256')!=OLD_HASH:
        raise ValueError('Expansion index is stale')
    if idx.get('passage_count')!=3566 or len(idx.get('documents',[]))!=3566:
        raise ValueError('Expansion index count mismatch')
    originalbytes=(repo/OLD_REL).read_bytes()
    if not snap.read_bytes().startswith(originalbytes):
        raise ValueError('Frozen corpus not an exact byte prefix of expansion')
    _,_,bm25=modules(repo)
    docs,batches=bm25.read_batches(snap)
    if len(docs)!=3566 or batches<=24:raise ValueError('Unexpected expanded batches')
    # Original reader validates passage hashes; explicitly check batch hashes
    # and batch token-accounting for every newly appended batch as well.
    appended=snap.read_bytes()[len(originalbytes):].decode('utf-8')
    new_batches=[json.loads(line) for line in appended.splitlines() if line.strip()]
    if len(new_batches)!=batches-24 or any(b.get('source_id')!=SOURCE_ID for b in new_batches):
        raise ValueError('Appended batch count or source identity mismatch')
    for b in new_batches:
        expected=hash_bytes('\n\n'.join(f"{p['passage_id']}\n{p['text']}" for p in b['passages']).encode('utf-8'))
        if b.get('batch_sha256')!=expected or b.get('passage_count')!=len(b['passages']):
            raise ValueError('Appended batch digest/count invalid: '+str(b.get('batch_id')))
        if b.get('source_token_count')!=sum(p['source_token_count'] for p in b['passages']):
            raise ValueError('Appended batch token count incorrect: '+str(b.get('batch_id')))
    original_passages={d['passage_id']:(d['text_sha256'],d['text']) for d in docs[:3466]}
    oldidx=json.loads((repo/OLD_INDEX_REL).read_text(encoding='utf-8'))
    if idx['documents'][:3466] != oldidx['documents']:
        raise ValueError('Original indexed document records changed in expanded index')
    for d in oldidx['documents']:
        if original_passages.get(d['passage_id'])!=(d['text_sha256'],d['text']):
            raise ValueError('Existing canonical passage changed in expansion: '+d['passage_id'])
    indexed={d['passage_id']:d for d in idx['documents']}
    if len(indexed)!=3566 or set(indexed)!={d['passage_id'] for d in docs}:
        raise ValueError('Indexed passage ID set differs from expanded source')
    for d in docs:
        x=indexed[d['passage_id']]
        if x['text']!=d['text'] or x['text_sha256']!=d['text_sha256'] or x['explicit_speaker']!=d['explicit_speaker']:
            raise ValueError('Index/corpus text or speaker mismatch: '+d['passage_id'])
    return idx

def build(repo:Path):
    facts=preflight(repo)
    seg,batcher,bm25=modules(repo)
    from transformers import AutoTokenizer
    # Preserve tokenizer identity; fail if pinned revision unavailable offline.
    tok=AutoTokenizer.from_pretrained(batcher.TOKENIZER_MODEL,revision=batcher.TOKENIZER_REVISION,
           use_fast=True,trust_remote_code=False,local_files_only=True)
    passages=make_passages(repo,seg)
    batches=pack_passages(passages,tok,batcher)
    old_bytes=(repo/OLD_REL).read_bytes()
    new_bytes=old_bytes+(''.join(json.dumps(b,ensure_ascii=False)+'\n' for b in batches)).encode('utf-8')
    newpath=repo/NEW_REL
    write_new(newpath,new_bytes)
    write_jsonl_new(repo/PASSAGES_REL,passages)
    idx=create_index(repo,newpath,bm25)
    write_new(repo/INDEX_REL,json.dumps(idx,ensure_ascii=False,separators=(',',':')).encode('utf-8'))
    unverified=[{'passage_id':p['passage_id'],'work':'Crito',
      'canonical_prefix_status':'NO_EXPLICIT_SPEAKER','text':p['text'],
      'review_note':'Leave unattributed; may be quotation or personified Laws inside Socrates narration. Do not infer.'}
      for p in passages if not p['text'].startswith(('SOCRATES:','CRITO:'))]
    if len(unverified)!=5:raise ValueError('Unexpected unverified speaker count')
    write_jsonl_new(repo/UNVERIFIED_REL,unverified)
    idx2=load_versioned_index(repo)
    if idx2['input_file_sha256']!=idx['input_file_sha256']:raise ValueError('Index verification mismatch')
    manifest={**facts, 'status':'BUILT_AND_VALIDATED_SOURCE_INDEX_ONLY',
       'expansion_version':VERSION,'new_passages':len(passages),'new_batches':len(batches),
       'expanded_passages':len(idx['documents']),'expanded_batches':idx['batch_count'],
       'new_corpus_path':NEW_REL,'expanded_corpus_sha256':hash_file(repo/NEW_REL),
       'new_passage_path':PASSAGES_REL, 'new_index_path':INDEX_REL,
       'new_index_sha256':hash_file(repo/INDEX_REL),
       'unverified_speaker_review_path':UNVERIFIED_REL,
       'speaker_attribution_note':'Only explicit passage-internal speaker prefixes are asserted; five continuation/quotation paragraphs retain no speaker label.',
       'frozen_s1_metrics_still_bound_to_old_corpus':True,
       'semantic_labels':'UNREVIEWED; existing P1A global contracts not changed',
       'no_real_gpu_conversation_yet':True}
    write_new(repo/REPORT_REL,(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode())
    return manifest

def main(argv=None):
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('command',choices=['preflight','build','verify','search'])
    ap.add_argument('--repo-root',default='.')
    ap.add_argument('--query',default='In Crito, why does Socrates think the opinion of the many is not decisive?')
    args=ap.parse_args(argv)
    repo=Path(args.repo_root).resolve()
    try:
        if args.command=='preflight':r=preflight(repo)
        elif args.command=='build':r=build(repo)
        elif args.command=='verify':
            i=load_versioned_index(repo);r={'status':'VERIFIED_EXPANDED_CORPUS_AND_INDEX','index_passages':i['passage_count'],
              'expanded_corpus_sha256':i['input_file_sha256'],'new_index_sha256':hash_file(repo/INDEX_REL)}
        else:
            i=load_versioned_index(repo)
            _,_,b=modules(repo)
            # Exact S1 v0.2 uncapped 20 candidate algorithm; no cross encoder.
            sys.path.insert(0,str(repo/'src/retrieval'))
            rmod=load_py(repo/'src/retrieval/s1_bm25_reranker_v0_2.py','s1_original_expanded_bm25_pool')
            pool=rmod.candidate_pool(i,args.query,candidate_k=20)
            r={'status':'PASS_EXPANDED_BM25_ONLY_SEARCH','query':args.query,'retriever':'BM25_POOL20_EXPANDED_ONLY_V0_1',
              'candidate_pool_size':len(pool),'candidate_ids':[x['passage_id'] for x in pool],
              'selected_top4':pool[:4],'index_sha256':hash_file(repo/INDEX_REL)}
        print(json.dumps(r,ensure_ascii=False,indent=2))
    except (OSError,RuntimeError,ValueError,ImportError) as e:
        print('CRITO EXPANSION BLOCKED: '+str(e),file=sys.stderr)
        return 2
    return 0
if __name__=='__main__':sys.exit(main())
