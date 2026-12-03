#!/usr/bin/env python3
"""Read-only schema discovery for eight v0.3 contract candidates.

Requires *actual* frozen v0.3 policy and a *real* frozen INQUIRY contract.
Reports mismatches and Courage one-facet uncertainty; never writes or changes files.
This is a diagnostic, not a formal strict-schema validator.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

BASE=Path('data/corpus_structure/semantic_support/contracts/v0_3')
STAGE=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3')
POLICY='d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'
WISDOM='8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8'

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--repo-root',default='.')
 args=ap.parse_args()
 root=Path(args.repo_root).resolve()
 policy=root/BASE/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
 exemplar=root/BASE/'themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json'
 if not policy.is_file() or sha(policy)!=POLICY or not exemplar.is_file() or sha(exemplar)!=WISDOM:
  print('SCHEMA PROBE: FAIL — missing/mismatching exact frozen policy or Wisdom exemplar')
  return 1
 source=read(exemplar); p=read(policy)
 print('SCHEMA PROBE: exact policy and frozen two-facet INQUIRY exemplar SHA-256 MATCH')
 print('Exemplar root keys:',json.dumps(sorted(source.keys())))
 print('Policy root keys:',json.dumps(sorted(p.keys())))
 print('Exemplar facet keys:',json.dumps(sorted(source['facets'][0].keys()) if isinstance(source.get('facets'),list) and source['facets'] else []))
 print('Exemplar source_candidate_reference keys:',json.dumps(sorted(source.get('source_candidate_reference',{}).keys())))
 print('Exemplar review_basis keys:',json.dumps(sorted(source.get('review_basis',{}).keys())))
 print('Exemplar provenance keys:',json.dumps(sorted(source.get('provenance',{}).keys())))
 print('Exemplar global_policy_reference keys:',json.dumps(sorted(source.get('global_policy_reference',{}).keys())))
 print('Exemplar decisive_obligations type:',type(source.get('decisive_obligations')).__name__)
 print('Exemplar actual facet count:',len(source.get('facets',[])))
 paths=sorted((root/STAGE/'candidate_json').glob('*.CANDIDATE.json'))
 print('Preview JSONs located:',len(paths))
 for path in paths:
  x=read(path)
  missing=set(source)-set(x)
  extra=set(x)-set(source)
  facet_missing=set(source['facets'][0])-set(x['facets'][0]) if source.get('facets') and x.get('facets') else set()
  facet_extra=set(x['facets'][0])-set(source['facets'][0]) if source.get('facets') and x.get('facets') else set()
  print('CANDIDATE:',x['theme_id'],'root_missing=',sorted(missing),'root_extra=',sorted(extra),'facet_missing=',sorted(facet_missing),'facet_extra=',sorted(facet_extra))
 print('ONE-FACET COURAGE GATE: NOT PROVEN FROM A TWO-FACET REFERENCE CONTRACT')
 print('Next: inspect the exact frozen policy/schema/validator restrictions and run a one-facet strict regression test. Do not infer permission from absence of errors.')
 print('SCHEMA PROBE: REPORT ONLY — schema certification and Mac/SOL comparisons NOT PERFORMED')
 return 0
if __name__=='__main__':sys.exit(main())
