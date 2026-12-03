#!/usr/bin/env python3
"""P1A v0.5.3 four-theme definition review checker. Read-only.

This checks original candidate bytes, exact review content, the analyst worksheet
and separately entered owner approval. It does not produce new definitions,
facet contracts, or frozen artifacts. Do not mistake successful analyst checks
for an owner signature or evidence that a source passage supports a theme.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

REL=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1/definition_reviews/four_flagged_v0_1')
SOURCE=Path('data/corpus_structure/themes/candidates')
MANIFEST='pre_review_manifest_v0_1.json'
WORKSHEET='four_flagged_theme_definition_review_preverified_v0_1.md'
DECISIONS=['REVISE_AS_SEPARATE_VERSION','ACCEPT_UNCHANGED','REVISE_AS_SEPARATE_VERSION','REVISE_AS_SEPARATE_VERSION']

def require(value,message):
    if not value: raise ValueError(message)

def hash_file(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root',default='.')
    parser.add_argument('--require-owner-signoff',action='store_true')
    args=parser.parse_args()
    root=Path(args.repo_root).resolve()
    b=root/REL
    try:
        manifest=json.loads((b/MANIFEST).read_text(encoding='utf-8'))
        worksheet=(b/WORKSHEET).read_text(encoding='utf-8')
        v={}
        for key,source_id in [('v0_4','v4'),('v0_5','v5')]:
            rec=manifest['source_files'][key]
            path=root/SOURCE/rec['filename']
            require(path.is_file(),f'Missing canonical {key}: {path}')
            require(hash_file(path)==rec['sha256'],f'Original source {key} hash differs')
            raw=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
            require(len(raw)==12 and len({x['candidate_id'] for x in raw})==12,f'Expected 12 unique {key} records')
            v[source_id]={x['candidate_id']:x for x in raw}
        require(set(v['v4'])==set(v['v5']), 'v0.4 and v0.5 IDs differ')
        rows=manifest['analyst_recommendations']
        require(len(rows)==4,'Expected exactly four flagged themes')
        require([r['new_recommendation'] for r in rows]==DECISIONS,'Unexpected reviewer decision sequence')
        require(len({r['candidate_id'] for r in rows})==4,'Duplicated reviewed candidate ID')
        for r in rows:
            source=v['v4'][r['candidate_id']]
            refined=v['v5'][r['candidate_id']]
            require(source['candidate_definition']==r['original_definition']==refined['candidate_definition'],'Original definition changed')
            require(source['candidate_theme_label']==r['original_theme_label']==refined['candidate_theme_label'],'Original label changed')
            require(source['structural_validation']=='STRUCTURALLY_VALID' and source['review_status']=='UNREVIEWED','Original source historical status changed')
            require(len(refined['evidence_refinement_issues'])==r['v0_5_evidence_refinement_issues_count'],'v0.5 issue count does not match')
            require(worksheet.count('> '+r['original_definition'])==1,'Original definition missing or duplicated: '+r['original_theme_label'])
            proposed=r['proposed_replacement_definition_review_only']
            if proposed:
                require(worksheet.count('> '+proposed)==1,'Replacement wording missing or modified: '+r['original_theme_label'])
            require('**Proposed owner decision for this theme:** `'+r['new_recommendation']+'`' in worksheet, 'Decision not reflected in worksheet: '+r['original_theme_label'])
        before=worksheet.split('\n## F. Single owner signoff',1)
        require(len(before)==2,'Cannot locate independent review content and signoff boundary')
        digest=hashlib.sha256(before[0].encode('utf-8')).hexdigest()
        require(digest==manifest['review_body_sha256_before_signoff'],'Analyst reviewed contents changed; prepare a new review version')
        require(worksheet.count('**Outside-review evidence checks (prechecked by analyst):**')==4,'Expected four analyst checklist groups')
        checks=re.findall(r'^- \[[ xX]\] ',worksheet,re.M)
        require(len(checks)==20 and len(re.findall(r'^- \[x\] ',worksheet,re.M))==20,'Expected all 20 outside-reviewer checks in the pre-reviewed version')
        def field(name):
            m=re.search(r'^\*\*'+re.escape(name)+r':\*\* `([^`]+)`',worksheet,re.M)
            require(m is not None,'Missing owner field: '+name)
            return m.group(1)
        decision=field('Owner overall decision')
        signer=field('Owner full-name confirmation')
        date_str=field('Owner signoff date (YYYY-MM-DD)')
        print('PASS: Original v0.4 and refined v0.5 hashes, 12 IDs and four exact definitions')
        print('PASS: Proposed 3 revisions and 1 exact-definition acceptance retained')
        print('PASS: Analyst rationale/text integrity and 20/20 pre-review checks')
        if decision=='PENDING' and signer=='PENDING' and date_str=='PENDING':
            print('OWNER SIGNOFF: PENDING (correct for pre-reviewed package)')
            if args.require_owner_signoff: return 1
            print('REVIEW PRECHECK: PASS — owner decision not yet recorded')
            return 0
        require(decision=='APPROVE_ALL_FOUR_AS_REVIEWED', 'Owner decision is not APPROVE_ALL_FOUR_AS_REVIEWED')
        require(signer=='Sarthak Pandey', 'Owner name confirmation not exact')
        require(re.fullmatch(r'\d{4}-\d{2}-\d{2}',date_str), 'Owner signoff date must be YYYY-MM-DD')
        d=dt.date.fromisoformat(date_str)
        require(d>=dt.date(2026,11,21),'Signoff cannot predate original checkpoint')
        print('OWNER SIGNOFF: APPROVED, exact name and date checked:',date_str)
        print('REVIEW PRECHECK: PASS — approval permits separately versioned proposal preparation, NOT contract freeze')
        return 0
    except (OSError,KeyError,ValueError,TypeError) as e:
        print('REVIEW PRECHECK: FAIL —',e,file=sys.stderr)
        return 2

if __name__=='__main__':
    raise SystemExit(main())
