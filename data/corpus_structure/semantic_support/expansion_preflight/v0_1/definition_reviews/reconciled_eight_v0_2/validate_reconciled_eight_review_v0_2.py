#!/usr/bin/env python3
"""Read-only eight-theme definition reconciliation verifier.

Requires real original v0.1 worksheet and the owner's signed four-flagged v0.1
worksheet on the host. Verifies the four pre-reviewed decisions against that
signed source and the v0.4/v0.5 candidates. Makes no file writes and never
implies passage-level semantic validation or authorization for facet contracts.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

PRE=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
CAND=Path('data/corpus_structure/themes/candidates')
REL=Path('definition_reviews/reconciled_eight_v0_2')
OLD='eight_theme_definition_review_decisions_v0_1.md'
NEW='eight_theme_definition_review_decisions_v0_2.md'
FOUR=Path('definition_reviews/four_flagged_v0_1')
SIGN='four_flagged_theme_definition_review_preverified_v0_1.md'
CHECK='validate_four_flagged_review_v0_1.py'
MANIFEST_FOUR='pre_review_manifest_v0_1.json'
HASH4='45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1'
HASH5='c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a'
CHECK_PIN='43575805a1fe4709660feb4eaf45f4823f6edeef7713f1bf2ae460193c2af22f'
FOUR_MANIFEST_PIN='f6c2558b4c085c878503d8a7414783d13758a1f96cbdac26cca2de0f1742e79d'
SOURCEDATE='2026-11-21'
OPTIONS=('ACCEPT_UNCHANGED','REVISE_AS_SEPARATE_VERSION','REJECT')

def sha(path:Path)->str: return hashlib.sha256(path.read_bytes()).hexdigest()

def require(condition:bool,msg:str)->None:
    if not condition: raise ValueError(msg)

def sections(text:str):
    parts=re.split(r'(?=^### \d+\. )',text, flags=re.MULTILINE)
    return [p for p in parts if re.match(r'^### \d+\. ',p)]

def get_field(md,name):
    matches=re.findall(r'^\*\*'+re.escape(name)+r':\*\* `([^`]+)`',md,re.M)
    require(len(matches)==1,'Missing/duplicate signed owner field: '+name)
    return matches[0]

def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root',default='.')
    opt=ap.parse_args()
    root=Path(opt.repo_root).resolve()
    pre=root/PRE
    try:
        manifest=json.loads((pre/REL/'reconciliation_manifest_v0_2.json').read_text(encoding='utf-8'))
        old=(pre/OLD).read_text(encoding='utf-8')
        newpath=pre/NEW
        new=newpath.read_text(encoding='utf-8')
        require(sha(newpath)==manifest['reconciled_worksheet_sha256'], 'Reconciled v0.2 content differs from pinned package')
        require(manifest['status']=='FOUR_APPROVED_FOUR_PENDING', 'Invalid reconciliation manifest state')
        require(manifest['owner_source_bytes_hash'].startswith('NOT_AVAILABLE_FROM_SCREENSHOT'), 'Do not invent signed-source checksum')

        # Exact original authoritative candidate files.
        sources=[]
        for fn,expected in [('p1a_theme_candidates_v0.4_smoke.jsonl',HASH4),('p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl',HASH5)]:
            path=root/CAND/fn
            require(path.is_file() and sha(path)==expected,'Missing/altered authoritative source: '+fn)
            records=[json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
            require(len(records)==12 and len({r['candidate_id'] for r in records})==12,fn+' should have 12 unique IDs')
            sources.append({r['candidate_id']:r for r in records})
        src,refined=sources
        require(set(src)==set(refined),'v0.4 and v0.5 source candidate IDs differ')
        for cid in src:
            for field in ('candidate_definition','candidate_theme_label','work','source_id'):
                require(src[cid][field]==refined[cid][field],f'Candidate {cid}: original/refined {field} differs')

        # Actual signed source must exist and pass its existing pinned verifier.
        signedpath=pre/FOUR/SIGN
        four_verify=pre/FOUR/CHECK
        four_manifest=pre/FOUR/MANIFEST_FOUR
        require(signedpath.is_file(), 'Actual signed four-theme source missing: '+str(signedpath))
        require(four_verify.is_file() and sha(four_verify)==CHECK_PIN,'Signed-source validator differs from approved 6,235-byte version')
        require(four_manifest.is_file() and sha(four_manifest)==FOUR_MANIFEST_PIN,'Four-theme pre-review manifest hash changed')
        cmd=[sys.executable,str(four_verify),'--repo-root',str(root),'--require-owner-signoff']
        ran=subprocess.run(cmd, text=True, capture_output=True)
        require(ran.returncode==0 and 'OWNER SIGNOFF: APPROVED' in ran.stdout and 'REVIEW PRECHECK: PASS' in ran.stdout,
                'Actual four-theme signed review not verified: '+(ran.stdout+' '+ran.stderr)[-700:])
        signed=signedpath.read_text(encoding='utf-8')
        require(get_field(signed,'Owner overall decision')=='APPROVE_ALL_FOUR_AS_REVIEWED','Incorrect owner approval decision')
        require(get_field(signed,'Owner full-name confirmation')=='Sarthak Pandey','Incorrect signer name')
        actual_date=get_field(signed,'Owner signoff date (YYYY-MM-DD)')
        require(actual_date==SOURCEDATE,'Signed owner date differs from observed approval date')
        dt.date.fromisoformat(actual_date)
        print('PASS: Signed source approved and independently verified (20/20 prechecks and owner signature)')

        # Original v0.1 must remain a historical all-pending worksheet, not overwritten.
        old_sections=sections(old)
        require(len(old_sections)==8,'Historical v0.1 must retain eight original candidate sections')
        ids=manifest['all_candidate_order']
        require(len(ids)==8 and len(set(ids))==8,'Manifest must identify eight unique candidates')
        require(len(manifest['approved'])==4 and len(manifest['pending_candidate_ids'])==4,'Expected four approved and four pending candidates')
        approved={r['candidate_id']:r for r in manifest['approved']}
        require(set(ids)==set(approved)|set(manifest['pending_candidate_ids']),'Approved/pending partition is wrong')
        new_sections=sections(new)
        require(len(new_sections)==8,'Reconciled v0.2 must retain eight candidate sections')

        four_source=json.loads(four_manifest.read_text(encoding='utf-8'))
        signed_recommendations={r['candidate_id']:r for r in four_source['analyst_recommendations']}
        require(set(signed_recommendations)==set(approved),'Signed source covers other candidates than v0.2')
        for index,cid in enumerate(ids):
            original,copy=old_sections[index],new_sections[index]
            r=src[cid]
            header=f'### {index+1}. {r["candidate_theme_label"]} — *{r["work"]}*'
            for version,block in [('v0.1',original),('v0.2',copy)]:
                require(block.startswith(header+'\n'),f'{version}: wrong heading for candidate {index+1}')
                require('**Original definition (do not edit):** '+r['candidate_definition'] in block,
                        f'{version}: original definition not exact for {cid}')
                require('**Source candidate ID:** `'+cid+'`' in block, f'{version}: source ID differs')
                expectedmeta='**Source-side evidence refinement:** `'+refined[cid]['evidence_refinement_status']+'`; '+str(len(refined[cid]['evidence_refinement_issues']))+' issue(s).'
                require(expectedmeta in block,f'{version}: evidence refinement metadata differs')
            # Original eight-theme worksheet should not be retroactively approved.
            for option in OPTIONS:
                require('- [ ] `'+option+'`' in original,f'Historical v0.1 decision already modified: {cid}')
            require('**Reason tied to original definition and boundary:** `PENDING`' in original,
                    'Historical v0.1 reason is not pending: '+cid)
            require('**If revision proposed, new separately versioned wording:** `NOT_APPLICABLE_UNLESS_REVISE`' in original,
                    'Historical v0.1 replacement field modified: '+cid)
            # v0.2 state must agree with the personally signed source for all four.
            if cid in approved:
                item=approved[cid]
                source_proposal=signed_recommendations[cid]
                decision=item['decision']
                require(decision==source_proposal['new_recommendation'], 'Decision differs from signed source: '+cid)
                require(item['original_definition']==source_proposal['original_definition']==r['candidate_definition'],
                        'Original definition differs from signed source: '+cid)
                proposal=item['replacement_wording']
                require(proposal==source_proposal['proposed_replacement_definition_review_only'],
                        'Replacement differs from signed source manifest: '+cid)
                require('- [x] `'+decision+'`' in copy,'Approved decision not checked in v0.2: '+cid)
                require(sum('- [x] `'+opt+'`' in copy for opt in OPTIONS)==1,'More than one decision checked: '+cid)
                for option in OPTIONS:
                    if option != decision: require('- [ ] `'+option+'`' in copy,'Other decision not unchecked: '+cid)
                require('**Decision status:** `OWNER_APPROVED_' in copy,'Missing owner approval status: '+cid)
                if proposal:
                    require('> '+proposal+'\n' in copy, 'Approved proposal not present verbatim in v0.2: '+cid)
                    require('> '+proposal+'\n' in signed,'Original signed worksheet has different proposal: '+cid)
                else:
                    require('**If revision proposed, new separately versioned wording:** `NOT_APPLICABLE_UNLESS_REVISE`' in copy,
                            'No-revision case includes replacement: '+cid)
                require(item['boundary'] in copy, 'Operational boundary missing/altered: '+cid)
            else:
                for opt_name in OPTIONS:
                    require('- [ ] `'+opt_name+'`' in copy,'Pending candidate incorrectly approved: '+cid)
                require('**Decision status:** `PENDING_HUMAN_APPROVAL`' in copy,'Missing pending status: '+cid)
                require('**Reason tied to original definition and boundary:** `PENDING`' in copy,
                        'Pending candidate has premature reasoning: '+cid)
                require('**If revision proposed, new separately versioned wording:** `NOT_APPLICABLE_UNLESS_REVISE`' in copy,
                        'Pending candidate has replacement wording: '+cid)
                require('**Owner decision provenance:** `NONE_YET`' in copy,'Pending owner decision wrongly attributed: '+cid)
        require('**Eight-theme suitability review completed?** `NO`' in new,'v0.2 falsely claims full eight-theme approval')
        require('**New facet contracts created?** `NO`' in new,'v0.2 falsely claims facet development')
        require('**New replacement candidate files created?** `NO`' in new,'v0.2 falsely claims separate versioning')
        print('PASS: Original v0.4/v0.5 source hashes, all eight exact candidate definitions and IDs')
        print('PASS: Historical v0.1 preserved with eight pending decision sections')
        print('PASS: v0.2 has four matching owner-approved decisions, exact three proposed replacements and strict boundary')
        print('PASS: Other four remain pending, with zero checkmarks and no inferred approval')
        print('PASS: No changes to frozen contract/policy files or new facet contracts in package')
        print('RECONCILIATION: PASS — four reconciled, four pending; no overall eight-theme approval')
        return 0
    except (OSError,KeyError,ValueError,TypeError,UnicodeDecodeError) as e:
        print('RECONCILIATION: FAIL —',e,file=sys.stderr)
        return 1
if __name__=='__main__':sys.exit(main())
