#!/usr/bin/env python3
"""Read-only validation of P1A eight-theme preflight against exact v0.4/v0.5 JSONL.

Does not write files and does not approve definitions or generate facet JSONs.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT_SRC=Path('data/corpus_structure/themes/candidates')
LOCAL=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')

def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,reason):
    if not ok:raise ValueError(reason)

def run(root):
    manifest=json.loads((root/LOCAL/'source_manifest_v0_1.json').read_text(encoding='utf-8'))
    candidates=[]
    for ver,key in [('v0_4','v04'),('v0_5','v05')]:
        d=manifest['generated_from_archived_source_files'][ver]
        p=root/ROOT_SRC/d['filename']
        require(p.is_file(),'Missing canonical source '+str(p))
        require(sha(p.read_bytes())==d['sha256'],'Altered canonical source: '+str(p))
        raw=[l for l in p.read_text(encoding='utf-8').splitlines() if l.strip()]
        rs=[json.loads(l) for l in raw]
        require(len(rs)==12==d['count'] and len(set(r['candidate_id'] for r in rs))==12,'Expected 12 unique candidates in '+key)
        candidates.append((raw,rs))
    raw4,rows4=candidates[0]
    raw5,rows5=candidates[1]
    v4={r['candidate_id']:(r,l) for r,l in zip(rows4,raw4)}
    v5={r['candidate_id']:(r,l) for r,l in zip(rows5,raw5)}
    require(set(v4)==set(v5),'Source IDs differ across versions')
    regpath=root/LOCAL/'remaining_eight_source_registry_v0_1.jsonl'
    reg=[json.loads(l) for l in regpath.read_text(encoding='utf-8').splitlines() if l.strip()]
    require(len(reg)==8 and len(set(r['source_candidate_id'] for r in reg))==8,'Registry must have exactly eight unique candidate IDs')
    require([r['source_candidate_id'] for r in reg]==manifest['remaining_candidate_ids'],'Registry/order does not match manifest')
    require(set(manifest['frozen_candidate_ids']).isdisjoint({r['source_candidate_id'] for r in reg}),'Frozen candidate erroneously included')
    require(set(manifest['frozen_candidate_ids']) | {r['source_candidate_id'] for r in reg}==set(v4),'12-candidate coverage incomplete')
    for n,r in enumerate(reg,1):
        cid=r['source_candidate_id']
        s,l4=v4[cid];t,l5=v5[cid]
        for field,src in [('source_id','source_id'),('source_work','work'),('original_theme_label','candidate_theme_label'),('exact_v0_4_definition','candidate_definition'),('original_v0_4_structural_validation','structural_validation'),('original_v0_4_review_status','review_status')]:
            require(r[field]==s[src],f'{n} {field} differs from original')
        require(s['candidate_definition']==t['candidate_definition'] and r['v0_5_definition_identical_to_v0_4'],f'{n} definition modified in v0.5')
        require(r['v0_4_candidate_line_sha256']==sha(l4.encode('utf-8')) and r['v0_5_candidate_line_sha256']==sha(l5.encode('utf-8')),f'{n} line fingerprints mismatch')
        require(r['v0_5_evidence_refinement_status']==t['evidence_refinement_status'] and r['v0_5_evidence_refinement_issues']==t['evidence_refinement_issues'],f'{n} evidence issues differ')
        require(r['definition_suitability_review']=='PENDING_HUMAN_REVIEW' and r['facet_contract_status']=='NOT_STARTED',f'{n} improperly approved or faceted in preflight')
        for neighbor in r['nearest_boundary_comparators']:
            require(neighbor['candidate_id'] in v4,'Unknown comparator candidate ID')
            require(v4[neighbor['candidate_id']][0]['candidate_theme_label']==neighbor['label'],'Comparator label mismatch')
    print('PASS: 12 source candidates unique and complete')
    print('PASS: original v0.4 and v0.5 file hashes match manifest')
    print('PASS: eight registry candidates exactly match original IDs, labels, definitions and source-line hashes')
    print('PASS: evidence-refinement issues and comparator references match source inventory')
    print('PASS: four frozen candidates excluded, no human approvals or new facet contracts represented')
    print('REGISTRY PREFLIGHT: PASS (source integrity only; human suitability review still pending)')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',default='.')
    args=p.parse_args()
    try:run(Path(args.repo_root).resolve())
    except (ValueError,KeyError,FileNotFoundError,TypeError,json.JSONDecodeError) as e:
        print('REGISTRY PREFLIGHT: FAIL',str(e),file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':raise SystemExit(main())
