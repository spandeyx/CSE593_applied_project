#!/usr/bin/env python3
"""Read-only P1A v0.5.3 remaining-four definition review validator.

Precheck proves worksheet integrity and pinned sources only; it cannot grant
owner consent. Use --require-owner-signoff after the human has personally read
and accepted all four original definitions and their scope restrictions.
"""
from __future__ import annotations
import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

REL = Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
HERE = REL / 'definition_reviews' / 'remaining_four_v0_1'
THEMES = Path('data/corpus_structure/themes/candidates')
POLICY = Path('data/corpus_structure/semantic_support/contracts/v0_3')
OWNER = 'Sarthak Pandey'
SIGNED_DECISION = 'APPROVE_ALL_FOUR_AS_REVIEWED'
SOURCE_4 = 'p1a_theme_candidates_v0.4_smoke.jsonl'
SOURCE_5 = 'p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl'
KEYS = ['Owner overall decision','Owner full-name confirmation','Owner signoff date (YYYY-MM-DD)']

def require(b, m):
    if not b: raise ValueError(m)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def field(text, name):
    values = re.findall(r'^\*\*'+re.escape(name)+r':\*\* `([^`]+)`\s*$',text,re.M)
    require(len(values)==1,f'Expected exactly one owner field: {name}')
    return values[0]

def normalized(text):
    for key in KEYS:
        pattern=r'^(\*\*'+re.escape(key)+r':\*\* `)[^`]+(`\s*)$'
        text,n=re.subn(pattern,lambda m:m.group(1)+'PENDING'+m.group(2),text,count=1,flags=re.M)
        require(n==1,f'Cannot normalize owner field: {key}')
    return text

def read_rows(path):
    require(path.is_file(),f'Missing original candidate data: {path}')
    rows=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
    require(len(rows)==12 and len({x['candidate_id'] for x in rows})==12,
            'Original file does not contain twelve unique candidates')
    return {r['candidate_id']:r for r in rows}

def run(root, require_owner=False):
    here=root/HERE
    manifest=json.loads((here/'pre_review_manifest_v0_1.json').read_text(encoding='utf-8'))
    worksheet=here/manifest['worksheet_filename']
    require(worksheet.is_file(),'Missing pre-reviewed human worksheet')
    text=worksheet.read_text(encoding='utf-8')
    data=normalized(text)
    require(hashlib.sha256(data.encode('utf-8')).hexdigest()==manifest['normalized_worksheet_sha256'],
            'Pre-reviewed content changed outside authorized signoff fields')
    require(manifest['owner_fields']==KEYS,'Owner field policy changed')
    require(manifest['status']=='OUTSIDE_REVIEW_PRECHECKED__OWNER_PENDING','Invalid pre-review manifest status')
    require(manifest['provenance']=='DEVELOPMENT_SET_INFORMED','Incorrect provenance')
    original4=root/THEMES/SOURCE_4
    original5=root/THEMES/SOURCE_5
    require(digest(original4)==manifest['source_sha256']['v0_4'],'Original v0.4 source hash changed')
    require(digest(original5)==manifest['source_sha256']['v0_5'],'Refined v0.5 source hash changed')
    rows4=read_rows(original4)
    rows5=read_rows(original5)
    require(set(rows4)==set(rows5),'Source candidate IDs differ between versions')
    original_v02=root/REL/'eight_theme_definition_review_decisions_v0_2.md'
    require(original_v02.is_file() and digest(original_v02)==manifest['reconciled_eight_v0_2_sha256'],
            'Previously reconciled v0.2 worksheet missing or modified')
    v02=original_v02.read_text(encoding='utf-8')
    require('four owner-approved definition-review outcomes' in v02.lower(),
            'Missing previous approval context')
    pol=root/POLICY/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
    require(pol.is_file() and digest(pol)==manifest['policy_sha256'],
            'Frozen global-policy hash changed')
    for label,sha in manifest['four_frozen_contract_sha256'].items():
        p=root/POLICY/'themes'/label/('p1a_v0_5_3_theme_facet_contract_'+label+'_v0_3.json')
        require(p.is_file() and digest(p)==sha,
                'Frozen previously approved contract missing/changed: '+label)
    print('PASS: Frozen policy and all four contract JSON SHA-256 values unchanged')
    require(len(manifest['reviewed_candidates'])==4,'Expected exactly four remaining review candidates')
    expected_labels=[]
    expected_ids=[]
    sections=re.split(r'(?=^## C\d+\. )',text,flags=re.M)
    sections=[s for s in sections if re.match(r'^## C\d+\. ',s)]
    require(len(sections)==4,'Expected exactly four detailed theme sections')
    all_checks=[]
    for i,(row,section) in enumerate(zip(manifest['reviewed_candidates'],sections),1):
        rid=row['candidate_id'];expected_ids.append(rid);expected_labels.append(row['original_label'])
        r4=rows4.get(rid);r5=rows5.get(rid)
        require(isinstance(r4,dict) and isinstance(r5,dict),'Unknown source candidate '+rid)
        require(r4['candidate_theme_label']==r5['candidate_theme_label']==row['original_label'],
                'Original label mismatch '+rid)
        require(r4['candidate_definition']==r5['candidate_definition']==row['original_definition'],
                'Original definition mismatch '+rid)
        require(r4['review_status']=='UNREVIEWED' and r4['structural_validation']=='STRUCTURALLY_VALID',
                'Historical source review status changed '+rid)
        require(r5['evidence_refinement_issues']==row['v0_5_issues'],
                'Recorded source-refinement warnings changed '+rid)
        require(r4['supporting_passage_ids']==row['original_source_refs'],
                'Original passage references changed '+rid)
        require(section.startswith(f'## C{i}. {row["original_label"]}'),
                'Theme order/title changed '+rid)
        require(f'`{rid}`' in section and f'> {r4["candidate_definition"]}' in section,
                'Theme section lacks exact definition or ID '+rid)
        require('**Independent recommendation:** `ACCEPT_UNCHANGED`' in section,
                'Theme recommendation differs from accepted pre-review '+rid)
        require('**Recommended owner decision for this candidate:** `ACCEPT_UNCHANGED`' in section,
                'Theme owner decision recommendation changed '+rid)
        marks=re.findall(r'^- \[([ xX])\] (.*)$',section,flags=re.M)
        require(len(marks)==6 and all(m.lower()=='x' for m,_ in marks),
                'Expected six checked analyst evidence statements for '+rid)
        all_checks+=marks
        # Corresponding candidate remains pending in v0.2.
        m=re.search(r'^### '+str([2,3,4,7][i-1])+r'\. .*?(?=^### |^## Reviewer and decision gate|\Z)',v02,flags=re.M|re.S)
        require(m is not None and rid in m.group(0) and
                '**Decision status:** `PENDING_HUMAN_APPROVAL`' in m.group(0) and
                '- [x]' not in m.group(0),
                'Earlier v0.2 still contains unapproved or changed candidate '+rid)
    require(len(set(expected_ids))==4 and len(all_checks)==manifest['analyst_checks_expected']==24,
            '24-check, 4-candidate analyst coverage mismatch')
    require(re.findall(r'^- \[([ xX])\] ',text,flags=re.M)==['x']*24,
            'Unexpected extra analyst review checkbox or unchecked statement')
    print('PASS: v0.4/v0.5 source file SHA-256s, all four exact original definitions, IDs, source refs and evidence warnings')
    print('PASS: Reconciled v0.2 retained exactly; four prior owner approvals preserved and four pending definitions unaltered')
    print('PASS: Analyst text fingerprint, 24/24 prechecks and four ACCEPT_UNCHANGED recommendations')
    current=[field(text,key) for key in KEYS]
    if not require_owner:
        if current==['PENDING']*3:
            print('OWNER SIGNOFF: PENDING (correct for unsigned pre-reviewed package)')
        else:
            require_owner=True
    if require_owner:
        require(current[0]==SIGNED_DECISION,'Owner decision missing or not APPROVE_ALL_FOUR_AS_REVIEWED')
        require(current[1]==OWNER,'Owner exact-name confirmation missing/incorrect')
        require(re.fullmatch(r'\d{4}-\d{2}-\d{2}',current[2]) is not None,
                'Owner signoff date missing or not YYYY-MM-DD')
        signed=datetime.date.fromisoformat(current[2])
        require(signed>=datetime.date(2026,11,21),
                'Owner signoff predates prior owner decision/reconciliation')
        print('OWNER SIGNOFF: APPROVED (all four exact original definitions), date',signed)
        print('REVIEW VALIDATION: PASS — four new owner-approved definition decisions; no facets/freeze authorized')
    else:
        print('REVIEW PRECHECK: PASS — final four-theme human approval NOT YET RECORDED')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root',default='.',help='Actual VideoAvatar repository root')
    ap.add_argument('--require-owner-signoff',action='store_true')
    args=ap.parse_args()
    try:
        run(Path(args.repo_root).resolve(),args.require_owner_signoff)
        return 0
    except (ValueError,KeyError,OSError,TypeError) as e:
        print('REVIEW VALIDATION: FAIL —',e,file=sys.stderr)
        return 1

if __name__=='__main__':
    raise SystemExit(main())
