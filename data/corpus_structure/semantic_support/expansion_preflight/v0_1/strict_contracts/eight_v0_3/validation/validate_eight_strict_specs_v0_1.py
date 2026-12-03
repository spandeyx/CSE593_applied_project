#!/usr/bin/env python3
"""Read-only P1A eight-theme strict-v0.3 assembly-spec preflight.

This validates the eight pinned proposals and deterministic coverage truth tables,
NOT the full frozen v0.3 contract schema, primary-passage entailment, or freeze.

Run --host-check to enforce the real repo's policy/frozen SHA pins and historical
owner-signed facet-calibration validator before any strict schema work.
"""
from __future__ import annotations
import argparse
import hashlib
import itertools
import json
import subprocess
import sys
from pathlib import Path

BASE=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
CONTRACTS=Path('data/corpus_structure/semantic_support/contracts/v0_3')
SOURCE=Path('data/corpus_structure/themes/candidates')
HERE=BASE/'strict_contracts/eight_v0_3'
FACETS=BASE/'facet_calibration/eight_drafts_v0_1'
REPLACEMENTS=BASE/'definition_candidates/replacements_v0_1'
REVIEW=BASE/'eight_theme_definition_review_decisions_v0_3.md'

def hashbytes(b): return hashlib.sha256(b).hexdigest()
def sha(p): return hashbytes(p.read_bytes())
def require(condition,msg):
    if not condition:raise ValueError(msg)
def getjson(p):return json.loads(p.read_text(encoding='utf-8'))

def required_files(root):
    folder=root/HERE
    manifest=getjson(folder/'assembly_manifest_v0_1.json')
    require(manifest.get('package')=='eight_strict_v0_3_candidate_assembly_preflight_v0_1', 'Wrong manifest identity')
    require(len(manifest['eight_draft_specs'])==8, 'Expected exactly 8 specs')
    replacement_manifest=getjson(root/REPLACEMENTS/'replacement_candidate_manifest_v0_1.json')
    require(manifest['review_v0_3_sha256']==replacement_manifest['review_source_v0_3_sha256'],'Upstream v0.3 hash changed in manifest')
    require(manifest['policy_sha256']==replacement_manifest['frozen_policy_v0_3_sha256'], 'Frozen policy pin differs')
    require(manifest['frozen_contract_shas']==replacement_manifest['frozen_contract_shas'],'Frozen contract pin differs')
    require(sha(root/REVIEW)==manifest['review_v0_3_sha256'], 'Definition-review v0.3 byte mismatch')
    require(len(set(e['slug'] for e in manifest['eight_draft_specs']))==8,'Duplicate theme slug')
    defs=[]
    cases=0
    output=[]
    for entry in manifest['eight_draft_specs']:
        sp=root/HERE/entry['spec_filename']
        require(sp.is_file() and sha(sp)==entry['spec_sha256'],'Spec modified/missing '+entry['slug'])
        obj=getjson(sp)
        require(obj['artifact_kind']=='P1A_V0_5_3_STRICT_V0_3_CONTRACT_ASSEMBLY_SPEC__NOT_YET_SCHEMA_CERTIFIED', 'Wrong artifact identity')
        require(obj['strict_schema_certification']=='PENDING_LOCAL_MAC_SOL' and obj['freeze_state']=='NOT_AUTHORIZED', 'Premature strict/freeze claim')
        require(obj['theme_id']==entry['slug'] and obj['source_theme_label']==entry['theme_label'], 'Theme identity mismatch')
        require(obj['policy_sha256']==manifest['policy_sha256'],'Policy reference mismatch')
        dp=root/FACETS/entry['draft_filename']
        require(dp.is_file() and sha(dp)==entry['draft_sha256'] and sha(dp)==obj['calibration_draft_sha256'], 'Original facet draft changed')
        source=getjson(dp)
        require(source['proposed_theme_type']==obj['theme_type']=='INQUIRY','Expected INQUIRY, no unilateral type changes')
        require(source['active_definition_exact']==obj['active_definition_exact'], 'Definition changed')
        require(source['original_candidate_id']==obj['original_candidate_id'], 'Original candidate mismatch')
        require(source['replacement_candidate_id']==obj['replacement_candidate_id'], 'Replacement candidate mismatch')
        require(obj['definition_choice']==source['approved_definition_choice'], 'Definition choice changed')
        require(obj['review_source_v0_3_sha256']==manifest['review_v0_3_sha256'], 'Wrong review source')
        require(obj['facets'] and len(obj['facets'])==entry['facets'], 'Facet count mismatch')
        expected_ids=['F'+str(i+1) for i in range(len(obj['facets']))]
        require([f['facet_id'] for f in obj['facets']]==expected_ids,'Facet ids wrong')
        require(obj['decisive_obligations']==expected_ids, 'Decisive obligations wrong')
        require(obj['direct_support_formula']==(' AND '.join(expected_ids))==entry['formula'],'Formula changed')
        require(obj['alternative_groups']==[] and obj['nondecisive_facets']==[],'Invented group or nondecisive facet')
        for s,t in zip(obj['facets'],source['proposed_facets']):
            require(s['facet_role']==t['proposed_role']=='REQUIRED' and
                    s['facet_text']==t['proposed_facet_text'] and
                    s['operational_boundary']==t['operational_boundary'] and
                    s['facet_name']==t['facet_name'], 'Facet text/role changed')
        require(obj['negative_boundaries']==source['negative_boundaries'], 'Negative boundaries changed')
        require(obj['provenance']=='DEVELOPMENT_SET_INFORMED' and obj['passage_level_semantic_evaluation']=='NOT_PERFORMED', 'Invalid evaluation claim')
        if len(obj['facets'])==1:
            require(obj['one_facet_architecture_gate']=='OPEN__MUST_BE_RESOLVED_AGAINST_FROZEN_STRICT_SCHEMA', 'Courage gap not preserved')
        else:
            require(obj['one_facet_architecture_gate']=='NOT_APPLICABLE','Non-courage schema gate altered')
        if obj['replacement_candidate_id'] is not None:
            r=replacement_manifest['replacement_files'][obj['source_theme_label']]
            require(r['candidate_id']==obj['replacement_candidate_id'] and r['definition_exact']==obj['active_definition_exact'], 'Replacement differs from approved proposal')
        else:
            require(obj['active_definition_exact']==obj['original_candidate_definition_exact'], 'Unchanged definition modified')
        # Only evaluate the precise Boolean requirement: we do not claim a semantic
        # label precedence result or a full v0.3 context gate here.
        n=len(obj['facets'])
        for tup in itertools.product((False,True),repeat=n):
            expected=all(tup)
            got=all(bool(tup[int(fid[1:])-1]) for fid in obj['decisive_obligations'])
            require(got==expected,'Deterministic required/AND truth-table mismatch')
            cases+=1
        defs.append(obj['active_definition_exact'])
        output.append((obj['theme_id'],len(obj['facets']),obj['direct_support_formula']))
    require(len(set(defs))==8,'Duplicate active definitions')
    require(cases==30, 'Expected 7 x 4 + 1 x 2 = 30 coverage states')
    previews=manifest.get('candidate_json_preview_files')
    require(isinstance(previews,list) and len(previews)==8,'Expected 8 strict-target preview JSONs')
    for entry in previews:
        name=entry['theme_id']
        match=next((e for e in manifest['eight_draft_specs'] if e['slug']==name),None)
        require(match is not None,'Unexpected candidate theme '+name)
        path=root/HERE/entry['candidate_filename']
        require(path.is_file() and sha(path)==entry['sha256'],'Candidate JSON changed: '+name)
        x=getjson(path)
        spec=getjson(root/HERE/match['spec_filename'])
        require(x['schema_name']=='P1A_Evidence_v0.5.3_ThemeFacetContract' and x['schema_version']=='v0.3' and x['theme_id']==name,'Candidate schema-target identity wrong')
        require(x['frozen_definition']==spec['active_definition_exact'] and x['theme_type']==spec['theme_type'],'Candidate definition/type changed')
        require(x['facets']==spec['facets'] and x['decisive_obligations']==spec['decisive_obligations'],'Candidate facet changes')
        require(x['direct_support_formula']==spec['direct_support_formula'] and x['alternative_groups']==[] and x['nondecisive_facets']==[],'Candidate formula/group change')
        require(x['source_candidate_reference']['candidate_id']==spec['original_candidate_id'] and x['source_candidate_reference']['replacement_candidate_id']==spec['replacement_candidate_id'],'Candidate source ID changes')
        require(x['global_policy_reference']['policy_sha256']==manifest['policy_sha256'],'Candidate policy pin wrong')
        require(x['review_basis']['facet_owner_approval']=='REQUIRES_HOST_VERIFICATION','False owner approval in preview')
        require(x['provenance']['development_exposure']=='DEVELOPMENT_SET_INFORMED','Candidate provenance wrong')
    return manifest, output, cases

def host(root, manifest):
    # Frozen files are read-only inputs; no write operations happen in this function.
    policy=root/CONTRACTS/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
    require(policy.is_file() and sha(policy)==manifest['policy_sha256'], 'Missing or modified frozen policy')
    for slug,h in manifest['frozen_contract_shas'].items():
        cp=root/CONTRACTS/'themes'/slug/('p1a_v0_5_3_theme_facet_contract_'+slug+'_v0_3.json')
        require(cp.is_file() and sha(cp)==h,'Frozen contract mismatch: '+slug)
    for key,fn in [('source_v0_4_sha256','p1a_theme_candidates_v0.4_smoke.jsonl'),('source_v0_5_sha256','p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl')]:
        cp=root/SOURCE/fn
        require(cp.is_file() and sha(cp)==manifest[key],'Original candidate source changed: '+fn)
    # Existing official validator validates eight signed facet decisions *and* signed
    # upstream definition approval; do not manufacture or copy a fake signature.
    cmd=[sys.executable,str(root/FACETS/'validate_eight_draft_calibration_v0_1.py'), '--repo-root',str(root),'--require-owner-signoff']
    result=subprocess.run(cmd,capture_output=True,text=True)
    require(result.returncode==0 and 'EIGHT-THEME FACET DRAFT PREFLIGHT: PASS' in result.stdout,
            'Official owner signoff preflight did not pass:\n'+(result.stdout+'\n'+result.stderr)[-1300:])

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root',default='.')
    ap.add_argument('--host-check',action='store_true')
    args=ap.parse_args()
    try:
        root=Path(args.repo_root).resolve()
        manifest,specs,cases=required_files(root)
        print('PASS: Eight candidate assembly specs fingerprinted and consistent with exact approved draft bytes')
        print('PASS: Seven two-facet AND formulas and one one-facet Courage formula (30/30 Boolean states)')
        print('PASS: Eight staged v0.3 contract JSON previews have exact source/facet/formula fingerprints')
        print('PASS: Original and replacement definitions/policy references preserved; no passage inference or freeze')
        for name,n,formula in specs: print('SPEC:',name,'facets=',n,'formula=',formula)
        if args.host_check:
            host(root,manifest)
            print('PASS: Host policy and four frozen contract hashes; source-file fingerprints')
            print('PASS: Existing official 8-facet owner signoff and upstream approval verified')
        else: print('NOTICE: Host owner signoff and frozen contract schema not checked (use --host-check on Mac)')
        print('SPEC PREFLIGHT: PASS — full strict-v0.3 schema compatibility not yet certified')
        return 0
    except (ValueError,KeyError,TypeError,OSError,IndexError) as exc:
        print('SPEC PREFLIGHT: FAIL:',exc,file=sys.stderr)
        return 1

if __name__=='__main__':sys.exit(main())
