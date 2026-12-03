#!/usr/bin/env python3
"""Explicit, one-time Mac-side download of pinned public reranker into HF_HOME.

No downloads occur during S1 inference, indexing, preflight, or evaluation.
"""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from huggingface_hub import snapshot_download

MODEL_ID='cross-encoder/ms-marco-MiniLM-L6-v2'
REV='233902d25c440f23af6f7d6e94d2946bac0bee0a'
FILES=['config.json','model.safetensors','tokenizer.json','tokenizer_config.json',
       'special_tokens_map.json','vocab.txt']

def main():
    path=Path(snapshot_download(repo_id=MODEL_ID, revision=REV, allow_patterns=FILES))
    if path.name!=REV:
        raise ValueError('Model cache checkout is not the pinned revision')
    present=[p for p in FILES if (path/p).is_file()]
    if 'model.safetensors' not in present or 'config.json' not in present:
        raise FileNotFoundError('Required pinned reranker weights/config missing')
    digests={p:hashlib.sha256((path/p).read_bytes()).hexdigest() for p in present}
    print(json.dumps({'model_id':MODEL_ID,'pinned_revision':REV,
                      'snapshot_absolute_path':str(path),'files_sha256':digests},indent=2))

if __name__=='__main__':main()
