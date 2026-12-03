#!/usr/bin/env python3
"""Read-only P1A eight-theme definition review v0.3 reconciliation verification.

Verifies two actual, separately owner-signed definition reviews through their pinned
legacy validators, exact original candidate rows, and the completed v0.3 successor.
Does not sign, freeze, edit files, draft facets, or certify passage-level semantics.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
REV = BASE/'definition_reviews'
V02 = BASE/'eight_theme_definition_review_decisions_v0_2.md'
V03 = BASE/'eight_theme_definition_review_decisions_v0_3.md'
V03DATA = REV/'reconciled_eight_v0_3/reconciliation_manifest_v0_3.json'
V02CHECK = REV/'reconciled_eight_v0_2/validate_reconciled_eight_review_v0_2.py'
V02MANIFEST = REV/'reconciled_eight_v0_2/reconciliation_manifest_v0_2.json'
FOUR_CHECK = REV/'four_flagged_v0_1/validate_four_flagged_review_v0_1.py'
FOUR_SIGN = REV/'four_flagged_v0_1/four_flagged_theme_definition_review_preverified_v0_1.md'
REMAIN_CHECK = REV/'remaining_four_v0_1/validate_remaining_four_definition_review_v0_1.py'
REMAIN_SIGN = REV/'remaining_four_v0_1/remaining_four_theme_definition_review_preverified_v0_1.md'
REMAIN_MANIFEST = REV/'remaining_four_v0_1/pre_review_manifest_v0_1.json'
CAND = Path('data/corpus_structure/themes/candidates')
CONTRACTS = Path('data/corpus_structure/semantic_support/contracts/v0_3')
OPTIONS=('ACCEPT_UNCHANGED','REVISE_AS_SEPARATE_VERSION','REJECT')

def require(ok,msg):
    if not ok:raise ValueError(msg)

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def section_list(doc):
    parts=re.split(r'(?=^### [1-8]\. )',doc,flags=re.M)
    return [part.split('## Reconciliation record and owner decision gate\n',1)[0]
            for part in parts if re.match(r'^### [1-8]\. ',part)]

def verify_independent_source(script,root,expected_marker,extra=()):
    proc=subprocess.run([sys.executable,str(script),'--repo-root',str(root),*extra],
                        stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    require(proc.returncode==0 and expected_marker in proc.stdout,
            f'Owner-approved source verifier failed ({script.name}): '+(proc.stdout+' '+proc.stderr)[-1800:])
    print('PASS: Owner-signed source verified:',script.name)

def verify(root):
    manifest=read_json(root/V03DATA)
    require(manifest.get('version')=='v0.3' and manifest.get('counts')==
            {'accept_unchanged':5,'revise_as_separate_version':3,'reject':0,'pending':0},
            'Manifest state/counts incorrect')
    v03path=root/V03
    require(v03path.is_file() and sha(v03path)==manifest['worksheet_sha256'],
            'Completed v0.3 worksheet differs from pinned copy')
    require(sha(root/V02)==manifest['previous_reconciled_v0_2_sha256'],
            'Approved v0.2 historical worksheet was modified')
    require(sha(root/V02CHECK)==manifest['previous_reconciled_v0_2_validator_sha256'],
            'Historical v0.2 validator was changed')
    require(sha(root/V02MANIFEST)==manifest['previous_reconciled_v0_2_manifest_sha256'],
            'Historical v0.2 manifest was changed')
    require(sha(root/REMAIN_CHECK)==manifest['remaining_four_validator_sha256'],
            'Remaining-four original validator was changed')
    require(sha(root/REMAIN_MANIFEST)==manifest['remaining_four_manifest_sha256'],
            'Remaining-four source-review manifest was changed')
    # Host is authoritative for original signed source bytes (not an archived unsigned ZIP).
    verify_independent_source(root/V02CHECK,root,'RECONCILIATION: PASS')
    verify_independent_source(root/REMAIN_CHECK,root,'REVIEW VALIDATION: PASS',('--require-owner-signoff',))
    # The v0.2 validator already invokes the four-flagged signed source validator.
    require((root/FOUR_SIGN).is_file() and (root/REMAIN_SIGN).is_file(), 'Missing actual owner-signed source worksheet(s)')
    print('PASS: Both separate owner-approved source reviews confirmed; no new v0.3 owner signature implied')

    # Complete original source registry, matching exact definition and punctuation.
    orig=[]
    for version,fn in [('v0_4','p1a_theme_candidates_v0.4_smoke.jsonl'),
                       ('v0_5','p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl')]:
        path=root/CAND/fn
        require(path.is_file() and sha(path)==manifest['original_source_sha256'][version],
                'Original source missing or hash mismatch: '+fn)
        records=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
        require(len(records)==12 and len({r['candidate_id'] for r in records})==12,
                'Source must contain twelve unique candidates: '+fn)
        orig.append({r['candidate_id']:r for r in records})
    o4,o5=orig
    require(set(o4)==set(o5),'Original/refined source candidate ID sets differ')

    # Explicitly verify pinned frozen policy and all four signed prior contract bytes.
    pins=read_json(root/REMAIN_MANIFEST)['four_frozen_contract_sha256']
    policy=CONTRACTS/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
    require(sha(root/policy)==manifest['policy_sha256'], 'Frozen global policy has changed')
    for label,hashval in pins.items():
        path=root/CONTRACTS/'themes'/label/('p1a_v0_5_3_theme_facet_contract_'+label+'_v0_3.json')
        require(path.is_file() and sha(path)==hashval,'Previously frozen contract has changed: '+label)
    print('PASS: Original v0.4/v0.5 sources and frozen policy/four contract hashes matched')

    old=(root/V02).read_text(encoding='utf-8')
    new=v03path.read_text(encoding='utf-8')
    v02secs=section_list(old)
    v03secs=section_list(new)
    ids=manifest['all_candidate_order']
    require(len(ids)==8 and len(set(ids))==8,'Manifest candidate IDs incomplete/duplicated')
    require(len(v02secs)==len(v03secs)==8,'Need exactly eight ordered sections in both worksheets')
    accepted={x['candidate_id']:x for x in manifest['remaining_approved_entries']}
    preserved=set(manifest['preserved_approved_candidate_ids'])
    require(len(accepted)==4 and len(preserved)==4 and not (set(accepted)&preserved) and
            set(ids)==set(accepted)|preserved,'Incomplete/overlapping owner approval sets')
    # Verify v0.3 source content/decisions as exact values for each candidate.
    resultcount={'ACCEPT_UNCHANGED':0,'REVISE_AS_SEPARATE_VERSION':0}
    for i,(id_,before,after) in enumerate(zip(ids,v02secs,v03secs)):
        r4=o4[id_];r5=o5[id_]
        for f in ('candidate_definition','candidate_theme_label','work','source_id'):
            require(r4[f]==r5[f],'v0.4/v0.5 record disagreement: '+id_+' field '+f)
        heading=f'### {i+1}. {r4["candidate_theme_label"]} — *{r4["work"]}*'
        require(before.startswith(heading) and after.startswith(heading),'Candidate order/title changed: '+id_)
        for s in [before,after]:
            require('**Source candidate ID:** `'+id_+'`' in s,'Candidate ID mismatch')
            require('**Original definition (do not edit):** '+r4['candidate_definition'] in s,
                    'Original exact definition differs for '+id_)
            require(f'**Source-side evidence refinement:** `{r5["evidence_refinement_status"]}`; '
                    f'{len(r5["evidence_refinement_issues"])} issue(s).' in s,
                    'Evidence-refinement status/count altered for '+id_)
        if id_ in preserved:
            require(before==after,'Previously approved v0.2 candidate section changed: '+id_)
            opts=[x for x in OPTIONS if '- [x] `'+x+'`' in after]
            require(len(opts)==1,'Previous approval not preserved: '+id_)
            resultcount[opts[0]]+=1
        else:
            info=accepted[id_]
            require('- [x] `ACCEPT_UNCHANGED`' in after,'New owner approval missing: '+id_)
            require(all('- [ ] `'+x+'`' in after for x in OPTIONS[1:]),
                    'Newly reviewed candidate erroneously marked revised/rejected: '+id_)
            require(after.count('- [x]')==1,'Multiple approvals in one theme: '+id_)
            require('**Decision status:** `OWNER_APPROVED_ORIGINAL_WITH_BOUNDARY`' in after,
                    'Missing accepted owner state: '+id_)
            for v in ('reviewer_assessment','operational_boundary','cross_theme_distinction'):
                require(info[v] in after,'Missing/altered reviewed text '+v+': '+id_)
            require('**Decision provenance:** Signed remaining-four v0.1 review' in after,
                    'Owner-source provenance missing for '+id_)
            require('**Owner decision provenance:** `OWNER_APPROVED_IN_REMAINING_FOUR_SOURCE`' in after,
                    'Owner-source decision status incorrectly attributed for '+id_)
            require('**If revision proposed, new separately versioned wording:** `NOT_APPLICABLE_UNLESS_REVISE`' in after,
                    'Unchanged accepted theme must not invent replacement wording: '+id_)
            require('**Decision status:** `PENDING_HUMAN_APPROVAL`' in before and
                    '- [x]' not in before,'Previous v0.2 pending theme was modified: '+id_)
            resultcount['ACCEPT_UNCHANGED']+=1
    require(resultcount=={'ACCEPT_UNCHANGED':5,'REVISE_AS_SEPARATE_VERSION':3},
            'Reconciled final decision totals are not 5 accepted and 3 revisions')
    require('**All eight definition suitability decisions reconciled?** `YES — CONDITIONAL_ON_VERIFIED_SIGNED_INPUTS`' in new,
            'Missing derived completion declaration')
    require('**New facet contracts created?** `NO`' in new and
            '**New replacement candidate files created?** `NO`' in new and
            '**Frozen policy/contracts altered?** `NO`' in new,
            'Scope limitation altered in reconciled worksheet')
    print('PASS: All 8 exact original definitions/IDs and v0.5 warnings retained; previous 4 decision sections byte-identical')
    print('PASS: Remaining 4 approved decisions and operational boundaries match independently signed source')
    print('PASS: 5 ACCEPT_UNCHANGED, 3 REVISE_AS_SEPARATE_VERSION, zero pending')
    print('EIGHT-THEME RECONCILIATION: PASS — definition decisions complete; no facets/freeze authorized')

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo-root',default='.',help='Actual VideoAvatar project root')
    args=parser.parse_args()
    try:
        verify(Path(args.repo_root).resolve())
        return 0
    except (OSError,ValueError,KeyError,TypeError,json.JSONDecodeError) as exc:
        print('EIGHT-THEME RECONCILIATION: FAIL —',exc,file=sys.stderr)
        return 1

if __name__=='__main__':sys.exit(main())
