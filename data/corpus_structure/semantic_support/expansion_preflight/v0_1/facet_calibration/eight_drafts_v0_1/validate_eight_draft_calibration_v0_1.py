#!/usr/bin/env python3
"""Read-only identity/integrity audit of 3 replacement candidates + 8 facet-calibration drafts.

Default mode requires actual eight-theme v0.3 host validation to pass, and independently
checks original source and frozen-policy/contract hashes. Nothing is signed/frozen here.
Use --internal-package-test only on a standalone copied test fixture; it explicitly
cannot verify the user's machine history or previously frozen bytes.
"""
from __future__ import annotations
import argparse, hashlib, json, re, subprocess, sys, datetime as dt
from pathlib import Path

P=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
R=P/'definition_candidates/replacements_v0_1'
C=P/'facet_calibration/eight_drafts_v0_1'
CAND=Path('data/corpus_structure/themes/candidates')
HIST=P/'definition_reviews/reconciled_eight_v0_3/validate_reconciled_eight_review_v0_3.py'
V03=P/'eight_theme_definition_review_decisions_v0_3.md'
V03MAN=P/'definition_reviews/reconciled_eight_v0_3/reconciliation_manifest_v0_3.json'
CONTRACTS=Path('data/corpus_structure/semantic_support/contracts/v0_3')


def require(expr,msg):
    if not expr:raise ValueError(msg)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def read_json(p):return json.loads(p.read_text(encoding='utf-8'))

def run(root,host=True, require_owner_signoff=False):
    manifest=read_json(root/R/'replacement_candidate_manifest_v0_1.json')
    require(manifest.get('package_type')=='DEFINITION_REPLACEMENTS_AND_FACET_CALIBRATION_PREVIEW' and
            manifest.get('package_version')=='v0.1' and manifest.get('new_frozen_contracts')==0 and
            manifest.get('facet_approvals')==0, 'Package provenance/state misleading')
    require(manifest.get('status')=='ANALYST_PRE_REVIEW__HUMAN_FACET_CALIBRATION_PENDING', 'Unexpected owner-approval state')
    require(manifest.get('approved_definition_decisions')=={'accept_original':5,'revision_proposals':3},'Wrong approved-definition counts')
    require(manifest.get('provenance')=='DEVELOPMENT_SET_INFORMED', 'Invalid source provenance')
    source=root/V03
    require(source.is_file() and sha(source)==manifest['review_source_v0_3_sha256'], 'v0.3 completed review missing or changed')
    require(sha(root/V03MAN)==manifest['review_source_manifest_v0_3_sha256'],'v0.3 manifest changed')
    review=source.read_text(encoding='utf-8')
    hist=read_json(root/V03MAN)
    require(hist['worksheet_sha256']==manifest['review_source_v0_3_sha256'] and
            hist['policy_sha256']==manifest['frozen_policy_v0_3_sha256'] and
            hist['counts']=={'accept_unchanged':5,'revise_as_separate_version':3,'reject':0,'pending':0},
            'v0.3 source-review acceptance/pins do not agree')
    data={}
    for version,field,filename in [('v0_4','original_source_v0_4_sha256','p1a_theme_candidates_v0.4_smoke.jsonl'),
                                   ('v0_5','original_source_v0_5_sha256','p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl')]:
        p=root/CAND/filename
        require(p.is_file() and sha(p)==manifest[field] and
                manifest[field]==hist['original_source_sha256'][version], 'Source hash mismatch '+version)
        rs=[json.loads(line) for line in p.read_text(encoding='utf-8').splitlines() if line.strip()]
        require(len(rs)==12 and len({r['candidate_id'] for r in rs})==12, 'Original candidate inventory incorrect '+version)
        data[version]={r['candidate_id']:r for r in rs}
    require(set(data['v0_4'])==set(data['v0_5']), 'Original candidate IDs differ')
    require(len(manifest['original_candidate_ids'])==8 and len(set(manifest['original_candidate_ids']))==8,
            'Missing/duplicate eight reviewed candidates')
    require(manifest['original_candidate_ids']==hist['all_candidate_order'], 'Reviewed original candidate order changed')
    section_parts=re.split(r'(?=^### [1-8]\. )',review,flags=re.M)
    sections=[s for s in section_parts if re.match(r'^### [1-8]\. ',s)]
    require(len(sections)==8,'Need eight exactly ordered source-review sections')
    expected_replacements={}
    expected_originals={}
    for i,(cid,s) in enumerate(zip(manifest['original_candidate_ids'],sections),1):
        orig=data['v0_4'][cid]; refined=data['v0_5'][cid]
        require(orig['candidate_definition']==refined['candidate_definition'] and
                orig['candidate_theme_label']==refined['candidate_theme_label'], 'Source definition/label change: '+cid)
        require(s.startswith('### '+str(i)+'. '+orig['candidate_theme_label']+' — *'+orig['work']+'*'), 'Section order differs')
        require('**Source candidate ID:** `'+cid+'`' in s, 'Original ID differs from approved v0.3')
        require('**Original definition (do not edit):** '+orig['candidate_definition'] in s,'Original definition differs')
        if '- [x] `REVISE_AS_SEPARATE_VERSION`' in s:
            mt=re.search(r'\*\*Approved replacement wording for separate versioning.*?\n\n> ([^\n]+)',s,re.S)
            require(mt is not None,'Missing approved replacement text for '+cid)
            expected_replacements[orig['candidate_theme_label']]=(cid,mt.group(1))
        else:
            require('- [x] `ACCEPT_UNCHANGED`' in s,'Not owner-accepted: '+cid)
            expected_originals[orig['candidate_theme_label']]=cid
    require(len(expected_replacements)==3 and len(expected_originals)==5,'Expected exactly 3 replacements + 5 unchanged')
    require(set(manifest['replacement_files'])==set(expected_replacements),'Replacement label set incorrect')
    require(set(manifest['draft_files'])==set(expected_originals)|set(expected_replacements),'Draft theme set incorrect')
    require(set(manifest['worksheet_files'])==set(manifest['draft_files']), 'Worksheet set differs from drafts')
    all_new_ids=[]
    for label,(orig_id,text) in expected_replacements.items():
        meta=manifest['replacement_files'][label]
        path=root/R/meta['filename']
        require(path.is_file() and sha(path)==meta['sha256'],'Missing or altered replacement: '+label)
        payload=read_json(path)
        require(payload['record_type']=='P1A_DEFINITION_REPLACEMENT_CANDIDATE' and
                payload['replacement_candidate_version']=='v0.1' and
                payload['status']=='VERSIONED_DEFINITION_CANDIDATE__UNFROZEN', 'Replacement state altered: '+label)
        require(payload['replacement_candidate_id']==meta['candidate_id']==orig_id+'__definition_replacement_v0_1', 'Replacement ID mismatch: '+label)
        require(payload['original_candidate_id']==orig_id and payload['original_candidate_label']==label and
                payload['original_candidate_definition_exact']==data['v0_4'][orig_id]['candidate_definition'] and
                payload['replacement_definition_exact']==meta['definition_exact']==text,
                'Replacement source, original or exact approved wording differs: '+label)
        require(payload['approval_basis']['decision']=='REVISE_AS_SEPARATE_VERSION' and
                payload['approval_basis']['decision_source_sha256']==manifest['review_source_v0_3_sha256'],
                'Replacement approved source not pinned: '+label)
        require(payload['development_exposure']=='DEVELOPMENT_SET_INFORMED' and
                payload['facet_contract_approval']=='NOT_REQUESTED' and
                payload['passage_level_semantic_validation']=='NOT_PERFORMED', 'Replacement overclaims validation: '+label)
        require(payload['v0_4_source_sha256']==manifest['original_source_v0_4_sha256'] and
                payload['v0_5_source_sha256']==manifest['original_source_v0_5_sha256'], 'Replacement original source SHA mismatch')
        all_new_ids.append(meta['candidate_id'])
    require(len(set(all_new_ids))==3 and not any(v in data['v0_4'] for v in all_new_ids),
            'Replacement IDs collide with original candidates')
    for label,meta in manifest['draft_files'].items():
        p=root/C/meta['filename']
        require(p.is_file() and sha(p)==meta['sha256'],'Missing/modified review-only facet draft '+label)
        draft=read_json(p)
        require(draft.get('artifact_kind')=='DRAFT_FACET_DECOMPOSITION_FOR_HUMAN_CALIBRATION__NOT_FINAL_CONTRACT' and
                draft.get('review_state')=='ANALYST_PRE_REVIEWED__OWNER_DECISION_PENDING' and
                draft.get('freeze_state')=='NOT_ELIGIBLE', 'Draft falsely marked approved/frozen: '+label)
        cid=draft['original_candidate_id']; require(cid in manifest['original_candidate_ids'],'Unknown draft candidate '+label)
        require(draft['original_candidate_definition_exact']==data['v0_4'][cid]['candidate_definition'] and
                draft['theme_label']==data['v0_4'][cid]['candidate_theme_label'], 'Draft original definition/label changed: '+label)
        if label in expected_replacements:
            repl=manifest['replacement_files'][label]
            require(draft['active_definition_exact']==expected_replacements[label][1] and
                    draft['replacement_candidate_id']==repl['candidate_id'] and
                    draft['approved_definition_choice']=='REPLACEMENT_V0_1' and
                    draft['definition_review_decision']=='REVISE_AS_SEPARATE_VERSION', 'Draft uses incorrect replacement: '+label)
        else:
            require(draft['active_definition_exact']==data['v0_4'][cid]['candidate_definition'] and
                    draft['replacement_candidate_id'] is None and
                    draft['approved_definition_choice']=='ORIGINAL_V0_4_EXACT' and
                    draft['definition_review_decision']=='ACCEPT_UNCHANGED', 'Unchanged draft improperly revised: '+label)
        policy=draft['global_policy_reference']
        require(policy['version']=='v0.3' and policy['sha256']==manifest['frozen_policy_v0_3_sha256'] and
                policy['no_policy_changes_authorized'] is True,'Global policy changed/replaced in draft: '+label)
        require(draft['proposed_theme_type']=='INQUIRY' and draft['theme_type_owner_approval']=='PENDING' and
                draft['formula_owner_approval']=='PENDING','Incorrect status/type proposal: '+label)
        facets=draft['proposed_facets']
        require(isinstance(facets,list) and 1<=len(facets)<=4,'Unreasonable draft facet count: '+label)
        ids=[f['facet_id'] for f in facets]
        require(ids==['F'+str(i) for i in range(1,len(ids)+1)] and
                all(f['proposed_role']=='REQUIRED' and f['owner_decision']=='PENDING' and
                    f['proposed_facet_text'] and f['operational_boundary'] for f in facets),
                'Facet IDs/roles/approval incorrect: '+label)
        require(draft['proposed_direct_support_formula']==' AND '.join(ids) and
                draft['proposed_alternative_groups']==[] and draft['proposed_nondecisive_facets']==[],
                'Draft formula/alternatives differ: '+label)
        require(draft['development_exposure']=='DEVELOPMENT_SET_INFORMED' and
                draft['passage_level_semantic_validation']=='NOT_PERFORMED', 'Draft overclaims model performance: '+label)
        mdt=manifest['worksheet_files'][label]
        md=root/C/mdt['filename']
        require(md.is_file() and sha(md)==mdt['sha256'],'Worksheet altered: '+label)
        text=md.read_text(encoding='utf-8')
        require('**Owner review decision:** `PENDING`' in text and
                '**Proposed full-support formula:** `'+draft['proposed_direct_support_formula']+'`' in text and
                draft['active_definition_exact'] in text and
                all(f['proposed_facet_text'] in text and f['operational_boundary'] in text for f in facets),
                'Worksheet content/owner state differs from draft: '+label)
    # The editable owner decision sheet is deliberately NOT hash-pinned: only controlled
    # decisions may change, while all source/proposal worksheets remain byte-pinned.
    form=(root/C/'eight_theme_facet_owner_decisions_v0_1.md')
    require(form.is_file(),'Missing consolidated owner calibration decision form')
    doc=form.read_text(encoding='utf-8')
    blocks=re.findall(r'(?m)^### ([1-8])\. (.*?)(?=^### [1-8]\. |^## Explicit architecture check|\Z)',doc,re.S|re.M)
    require(len(blocks)==8,'Owner review form must contain eight numbered sections')
    opts=('ACCEPT_DRAFT_AS_WRITTEN','ACCEPT_WITH_REVISIONS','REJECT_AND_REDESIGN')
    choices=[]
    for n,(num,content) in enumerate(blocks,1):
        expected_label=list(manifest['draft_files'])[n-1]
        require(int(num)==n and content.startswith(expected_label+'\n'),'Owner decision sections reordered or altered')
        statuses=[(x, re.search(r'(?m)^- \[([ xX])\] `'+re.escape(x)+r'`$',content)) for x in opts]
        require(all(m is not None for _,m in statuses),'Owner form has missing decision options')
        selected=[x for x,m in statuses if m.group(1).lower()=='x']
        require(len(selected)<=1,'Multiple decisions checked for '+expected_label)
        choices.append(selected[0] if selected else 'PENDING')
    selected_courage=re.findall(r'(?m)^- \[([ xX])\] `(ACCEPT_ONE_FACET_SUBJECT_TO_SCHEMA_VALIDATION|REQUEST_REDESIGN_BEFORE_CONTRACT)`$',doc)
    require(len(selected_courage)==2, 'Courage schema acknowledgment options altered')
    courage_choice=[n for checked,n in selected_courage if checked.lower()=='x']
    require(len(courage_choice)<=1,'Multiple courage schema choices selected')
    def field(name):
        mt=re.search(r'(?m)^\*\*'+re.escape(name)+r':\*\* `([^`]+)`',doc)
        require(mt is not None,'Missing owner field '+name)
        return mt.group(1)
    decision=field('Owner overall decision')
    if require_owner_signoff:
        require(choices==['ACCEPT_DRAFT_AS_WRITTEN']*8,
                'Eight individually accepted facet decisions required; revisions need a new candidate version')
        require(courage_choice==['ACCEPT_ONE_FACET_SUBJECT_TO_SCHEMA_VALIDATION'],
                'One-facet courage caveat must be acknowledged before signing')
        require(decision=='APPROVE_ALL_EIGHT_FACET_DRAFTS_FOR_CONTRACT_PREPARATION',
                'Overall owner approval still pending')
        require(field('Owner full-name confirmation')=='Sarthak Pandey','Owner full name does not match historical source')
        signed=field('Owner signoff date (YYYY-MM-DD)')
        require(re.fullmatch(r'\d{4}-\d{2}-\d{2}',signed) is not None, 'Signoff date not YYYY-MM-DD')
        day=dt.date.fromisoformat(signed)
        require(day>=dt.date(2026,11,21),'Facet signoff predates definition signoff')
        print('PASS: Eight individually owner-approved proposals + one-facet caveat; date',signed)
    else:
        print('OWNER FACET CALIBRATION:', 'PENDING' if decision=='PENDING' else 'RECORDED__NOT_OWNER_VERIFIED_UNLESS_REQUIRE_FLAG')
    if host:
        policy=root/CONTRACTS/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
        require(policy.is_file() and sha(policy)==manifest['frozen_policy_v0_3_sha256'],
                'Frozen policy missing/changed')
        for slug,pin in manifest['frozen_contract_shas'].items():
            p=root/CONTRACTS/'themes'/slug/('p1a_v0_5_3_theme_facet_contract_'+slug+'_v0_3.json')
            require(p.is_file() and sha(p)==pin,'Frozen contract changed/missing: '+slug)
        result=subprocess.run([sys.executable,str(root/HIST),'--repo-root',str(root)],capture_output=True,text=True)
        require(result.returncode==0 and 'EIGHT-THEME RECONCILIATION: PASS' in result.stdout,
                'Owner-signed v0.3 reconciliation does not verify: '+(result.stdout+' '+result.stderr)[-1200:])
        print('PASS: Frozen policy and four contracts unchanged; signed v0.3 predecessor verified')
    else:
        print('INTERNAL PACKAGE CHECK ONLY: Host policy, owner-signoff chain and physical Mac/SOL runs NOT verified')
    print('PASS: Both original v0.4/v0.5 source hashes and exact eight v0.3 decisions')
    print('PASS: 3 versioned replacements with unique IDs and exact approved wording')
    print('PASS: 8 draft JSON decompositions + 8 Markdown worksheets, all owner decisions PENDING')
    print('PASS: No finalized contracts, signed calibration, passage-level evaluation or freeze claims')
    print('EIGHT-THEME FACET DRAFT PREFLIGHT: PASS — '+('owner approved drafts for strict contract preparation; no freeze authorized' if require_owner_signoff else 'owner calibration still required'))


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root',default='.')
    ap.add_argument('--internal-package-test',action='store_true',help=argparse.SUPPRESS)
    ap.add_argument('--require-owner-signoff',action='store_true',help='Require independently accepted eight-facet draft owner review')
    args=ap.parse_args()
    try:run(Path(args.repo_root).resolve(),host=not args.internal_package_test,require_owner_signoff=args.require_owner_signoff)
    except (ValueError, KeyError, TypeError, OSError, json.JSONDecodeError) as e:
        print('EIGHT-THEME FACET DRAFT PREFLIGHT: FAIL —',e,file=sys.stderr)
        return 1
    return 0
if __name__=='__main__':sys.exit(main())
