#!/usr/bin/env python3
"""Read-only reconciliation and contract export for adding upstream-normalized Crito to S1.

Safely exports actual repository ingestion/index code for exact downstream implementation.
Does not alter canonical batches, S1 indexes, model weights, or original corpus.
"""
from __future__ import annotations
import argparse
import ast
import csv
import hashlib
import json
import re
import sys
import zipfile
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

SOURCE_ID = 'plato_crito_jowett_gutenberg_1657'
EXPECTED_NORMALIZED_SHA256 = '4bfe860a921312773e382ef567f481210e38cf52303bfb3c64dd0fda0c8d6386'
EXPECTED_RAW_SHA256 = '8f7e8c4cdb7ad512603f9359d5e7ce5c3aa281f7c83a07ac08c07bad90f9faae'
EXPECTED_OLD_CANONICAL_SHA256 = '1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021'
SOURCE_REL = f'data/sources/normalized/{SOURCE_ID}.txt'
RAW_REL = f'data/sources/raw/plato_jowett/{SOURCE_ID}.txt'
CANONICAL_REL = 'data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl'
INDEX_REL = 'results/s1/v0_1/index/canonical_bm25_v0_1.json'
MANIFEST_REL = 'results/normalization/normalization_output_manifest_v0.1.csv'
REQUIRED_CODE = [
    'src/corpus_structure/build_corpus_structure_passages.py',
    'src/corpus_structure/build_theme_mapping_batches.py',
    'src/retrieval/s1_canonical_bm25_v0_1.py',
]
OPTIONAL_CODE = [
    'src/retrieval/s1_bm25_reranker_v0_2.py',
    'src/inference/s1_expanded_bm25_chat_v0_1.py',
    'src/data/normalize_corpus.py',
    'src/evaluation/s1_final_integration_audit_v0_1.py',
]


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for buf in iter(lambda: f.read(1024*1024), b''):
            h.update(buf)
    return h.hexdigest()


def existing_file_info(root: Path, rel: str, expected_sha: str | None = None) -> dict:
    p = root / rel
    if not p.is_file():
        return {'path': rel, 'exists': False, 'sha256': None, 'matches_pin': False if expected_sha else None}
    digest = sha256_file(p)
    return {'path': rel, 'exists': True, 'size_bytes': p.stat().st_size,
            'sha256': digest, 'matches_pin': digest == expected_sha if expected_sha else None}


def load_canonical_summary(path: Path) -> tuple[dict, dict]:
    sources = Counter()
    works = Counter()
    all_ids = set()
    batch_count = 0
    duplicate_count = 0
    total = 0
    examples: dict[str, dict] = {}
    all_batch_keys = set()
    all_passage_keys = set()
    with path.open(encoding='utf-8') as f:
        for i, line in enumerate(f, 1):
            if not line.strip():
                continue
            row = json.loads(line)
            if not isinstance(row, dict) or not isinstance(row.get('passages'), list):
                raise ValueError(f'Unexpected canonical row structure at line {i}')
            batch_count += 1
            all_batch_keys.update(row.keys())
            for p in row['passages']:
                if not isinstance(p, dict):
                    raise ValueError(f'Non-object passage at line {i}')
                all_passage_keys.update(p.keys())
                total += 1
                pid = p.get('passage_id')
                if pid in all_ids:
                    duplicate_count += 1
                all_ids.add(pid)
                work = str(p.get('work') or row.get('work') or '')
                source = str(p.get('source_id') or row.get('source_id') or '')
                works[work] += 1
                sources[source] += 1
                if work.lower() in ('laches','apology','euthyphro') and work not in examples:
                    # Full passage record for schema verification; these are public-domain works.
                    examples[work] = {'batch_line': i, 'batch_metadata': {k: v for k, v in row.items() if k != 'passages'}, 'passage': p}
    return ({'batches': batch_count, 'passages': total, 'duplicate_id_count': duplicate_count,
             'by_work': dict(works), 'by_source_id': dict(sources),
             'canonical_batch_keys': sorted(all_batch_keys), 'canonical_passage_keys': sorted(all_passage_keys),
             'crito_count': sum(n for w, n in works.items() if w.casefold() == 'crito')}, examples)


def parse_functions(path: Path) -> list[dict]:
    try:
        module = ast.parse(path.read_text(encoding='utf-8'))
        return [{'name': node.name, 'line': node.lineno} for node in module.body
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
    except (UnicodeError, SyntaxError) as exc:
        return [{'parse_error': str(exc)}]


def execute(root: Path, output: Path) -> tuple[dict, Path]:
    if output == root or output == root / 'data' or output == root / 'results' or output == root / 'src':
        raise ValueError('Output must be a separate report directory, never a corpus path')
    output.mkdir(parents=True, exist_ok=True)
    report: dict = {
        'audit': 'CRITO_UPSTREAM_RECONCILIATION_AND_CONTRACT_EXPORT_V0_1',
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'source_id': SOURCE_ID,
        'principle': 'Original Gutenberg normalized source is preferred over MIT alternate transcription if verified.',
        'source': existing_file_info(root, SOURCE_REL, EXPECTED_NORMALIZED_SHA256),
        'raw': existing_file_info(root, RAW_REL, EXPECTED_RAW_SHA256),
        'original_canonical': existing_file_info(root, CANONICAL_REL, EXPECTED_OLD_CANONICAL_SHA256),
        'original_index': existing_file_info(root, INDEX_REL),
        'normalization_output_manifest': existing_file_info(root, MANIFEST_REL),
        'code': {rel: existing_file_info(root, rel) for rel in REQUIRED_CODE + OPTIONAL_CODE},
        'corpus_mutated': False,
        'index_mutated': False,
        'source_comparison_note': 'MIT staging source is an independent transcription and is not substituted here.',
    }
    if report['source']['exists']:
        content = (root / SOURCE_REL).read_text(encoding='utf-8-sig')
        report['normalized_crito'] = {'character_count': len(content),
            'speakers': dict(Counter(re.findall(r'(?m)^\s*(SOCRATES|CRITO):', content))),
            'start_sample': content[:240], 'end_sample': content[-240:]}
    manifest_match = None
    if report['normalization_output_manifest']['exists']:
        with (root / MANIFEST_REL).open(encoding='utf-8-sig', newline='') as f:
            matches = [r for r in csv.DictReader(f) if r.get('source_id') == SOURCE_ID]
        if len(matches) == 1:
            manifest_match = matches[0]
    report['normalized_manifest_crito_row'] = manifest_match
    examples = {}
    if report['original_canonical']['exists']:
        summary, examples = load_canonical_summary(root / CANONICAL_REL)
        report['canonical_schema_summary'] = summary
    if report['original_index']['exists']:
        idx = json.loads((root / INDEX_REL).read_text(encoding='utf-8'))
        docs = idx.get('documents') or []
        report['original_index_schema_summary'] = {
            'top_level_keys': sorted(idx.keys()), 'document_count': len(docs),
            'first_document_keys': sorted(docs[0]) if docs else [],
            'input_file_sha256': idx.get('input_file_sha256'),
            'crito_document_count': sum(1 for x in docs if str(x.get('work','')).casefold() == 'crito'),
        }
    report['code_top_level_definitions'] = {
        rel: parse_functions(root / rel) for rel in REQUIRED_CODE + OPTIONAL_CODE if (root / rel).is_file()
    }
    blockers = []
    for k in ('source', 'original_canonical'):
        if report[k].get('matches_pin') is not True:
            blockers.append(k + '_MISSING_OR_SHA_MISMATCH')
    for rel in REQUIRED_CODE:
        if not report['code'][rel]['exists']:
            blockers.append('MISSING_CODE:' + rel)
    if report.get('canonical_schema_summary', {}).get('duplicate_id_count', 0):
        blockers.append('EXISTING_DUPLICATE_CANONICAL_IDS')
    if report.get('canonical_schema_summary', {}).get('passages') not in (None, 3466):
        blockers.append('ORIGINAL_PASSAGE_COUNT_UNEXPECTED')
    if report.get('canonical_schema_summary', {}).get('crito_count', 0):
        blockers.append('CRITO_ALREADY_IN_CANONICAL__NO_DUPLICATE_ADD')
    if report.get('original_index_schema_summary', {}).get('crito_document_count', 0):
        blockers.append('CRITO_ALREADY_IN_INDEX__NO_DUPLICATE_ADD')
    report['blockers'] = blockers
    report['status'] = 'READY_FOR_EXACT_CORPUS_INTEGRATION_DESIGN' if not blockers else 'BLOCKED_FOR_REVIEW'
    report_path = output / 's1_crito_upstream_contract_report_v0_1.json'
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    examples_path = output / 'canonical_passage_schema_examples_v0_1.json'
    examples_path.write_text(json.dumps(examples, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    bundle_path = output / 's1_crito_exact_repo_contract_review_v0_1.zip'
    with zipfile.ZipFile(bundle_path, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(report_path, report_path.name)
        z.write(examples_path, examples_path.name)
        # These are strictly allowlisted, not a recursive archive of private project files.
        for rel in [SOURCE_REL, RAW_REL, MANIFEST_REL] + REQUIRED_CODE + OPTIONAL_CODE:
            p = root / rel
            if p.is_file(): z.write(p, rel)
    return report, bundle_path


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root', default='.')
    ap.add_argument('--out-dir', default='results/s1/crito_expansion_contract_v0_1')
    a = ap.parse_args(argv)
    root = Path(a.repo_root).resolve()
    out = Path(a.out_dir)
    if not out.is_absolute(): out = root / out
    try:
        r, bundle = execute(root, out)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f'CRITO CONTRACT AUDIT FAILED: {exc}', file=sys.stderr)
        return 2
    print('STATUS:', r['status'])
    print('Normalized Gutenberg Crito:', r['source']['exists'], 'SHA-256 verified:', r['source']['matches_pin'])
    print('Old canonical:', r['original_canonical']['matches_pin'])
    print('Original indexed:', r['original_index']['exists'])
    print('Canonical summary:', r.get('canonical_schema_summary', {}).get('passages'), 'passages')
    print('Blockers:', r['blockers'])
    print('REVIEW BUNDLE:', bundle)
    return 0 if not r['blockers'] else 2

if __name__ == '__main__':
    raise SystemExit(main())
