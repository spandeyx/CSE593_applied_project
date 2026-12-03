#!/usr/bin/env python3
"""Definition-only DRAFT precheck. No modifications; not passage-level validation.

Run from anywhere. Requires authoritative v0.3 policy and canonical candidate
JSONLs in the repository. Intentionally does NOT accept older policy bundles.
"""
import hashlib
import itertools
import json
import sys
from pathlib import Path

THEME_DIR = Path(__file__).resolve().parent
BASE = THEME_DIR.parents[1]  # v0_3 (theme -> themes -> v0_3)
REPO = BASE.parents[4]
SRC = REPO / 'data/corpus_structure/themes/candidates'
POL = BASE / 'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
THEME = 'the_relationship_between_justice_and_piety'
CAND = 'plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_02'
DEF = 'The question of whether piety is a subset of justice or a distinct moral domain, and whether actions that are just may or may not be pious.'
POL_SHA = 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'
V04_SHA = '45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1'
V05_SHA = 'c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a'
CHECKS = []

def check(label, predicate):
    result = bool(predicate)
    CHECKS.append((label, result))
    print(('PASS' if result else 'FAIL') + ': ' + label)

def exact_bytes(path, sha):
    data = path.read_bytes()
    check('SHA256 exact: ' + path.name, hashlib.sha256(data).hexdigest() == sha)
    return data

def select_record(path, sha):
    lines = exact_bytes(path, sha).decode('utf8').splitlines()
    rows = [json.loads(line) for line in lines if line.strip()]
    found = [r for r in rows if r.get('candidate_id') == CAND]
    check('One exact candidate in ' + path.name, len(found) == 1)
    if len(found) != 1:
        raise ValueError('Expected one exact source candidate')
    return found[0]

def aggregate(states, context='SUFFICIENT', challenge='ABSENT', relevance=None):
    if context == 'CONTEXT_REQUIRED':
        return 'CONTEXT_REQUIRED'
    if challenge == 'PRESENT':
        return 'CHALLENGES'
    num_supported = sum(x == 'SUPPORTED' for x in states)
    if num_supported == len(states):
        return 'DIRECT_SUPPORT'
    if num_supported:
        return 'QUALIFIED_SUPPORT'
    if relevance == 'RELATED':
        return 'RELATED_ONLY'
    if relevance == 'UNRELATED':
        return 'NO_SUPPORT'
    raise ValueError('Theme relevance required if neither decisive obligation supported')

def workflow(label, level, unresolved=False):
    if unresolved:
        return 'HUMAN_REVIEW'
    if label == 'CONTEXT_REQUIRED':
        return 'CONTEXT_ESCALATION_REQUIRED' if level in ('C0','C1') else 'HUMAN_REVIEW'
    return 'RESOLVED'

def main():
    policy=json.loads(exact_bytes(POL, POL_SHA))
    v04=select_record(SRC/'p1a_theme_candidates_v0.4_smoke.jsonl',V04_SHA)
    v05=select_record(SRC/'p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl',V05_SHA)
    con=json.loads((THEME_DIR/'p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_draft_v0_1.json').read_text(encoding='utf8'))

    check('Exact definition preserved from v0.4 and v0.5',v04['candidate_definition']==v05['candidate_definition']==con['frozen_definition']==DEF)
    check('Candidate ID, source and label stable', all(v04[k]==v05[k] for k in ('candidate_id','candidate_theme_label','source_id','work')))
    check('Correct original source work and label', v04['source_id']=='plato_euthyphro_jowett_gutenberg_1642' and v04['work']=='Euthyphro' and v04['candidate_theme_label']=='the relationship between justice and piety')
    check('Historical source candidate not falsely approved',v04['review_status']=='UNREVIEWED' and v05['review_status']=='UNREVIEWED' and con['source_candidate_reference']['candidate_record_review_status_at_draft']=='UNREVIEWED')
    check('Both candidate records structurally valid',v04['structural_validation']=='STRUCTURALLY_VALID' and v05['structural_validation']=='STRUCTURALLY_VALID')
    check('v0.5 refinement warnings reported without treating definition as invalid',v05.get('evidence_refinement_status')=='STRUCTURAL_ISSUES' and len(v05.get('evidence_refinement_issues',[]))==2)
    check('Source record SHA hashes referenced correctly',con['source_candidate_reference']['candidate_file_sha256_at_draft']==V04_SHA and con['source_candidate_reference']['refined_file_sha256_at_draft']==V05_SHA)
    check('Global policy reference exact', con['global_policy_reference']['policy_sha256']==POL_SHA and con['global_policy_reference']['policy_version']=='v0.3')
    check('Schema, version, theme ID and type correct',con['schema_name']=='P1A_Evidence_v0.5.3_ThemeFacetContract' and con['schema_version']=='v0.3' and con['theme_id']==THEME and con['theme_type']=='INQUIRY')
    check('Policy recognizes INQUIRY facet states',policy['theme_types']['INQUIRY']['facet_relations']==['SUPPORTED','NOT_ESTABLISHED'])
    check('INQUIRY facet challenges are forbidden',policy['challenge_policy']['INQUIRY']['facet_level_CHALLENGED_allowed'] is False)
    check('Theme-level challenge requires challenged presupposition target',policy['theme_types']['INQUIRY']['theme_level_challenge_target_required'] is True)
    check('Two facets F1/F2 required',[(f['facet_id'],f['facet_role']) for f in con['facets']]==[('F1','REQUIRED'),('F2','REQUIRED')])
    check('No false ONE_OF or NONDECISIVE facets',con['alternative_groups']==[] and con['nondecisive_facets']==[])
    check('Obligation structure exact',con['decisive_obligations']==[{'obligation_id':'O1','type':'FACET','reference':'F1'},{'obligation_id':'O2','type':'FACET','reference':'F2'}])
    check('Both dimensions needed for direct support',con['direct_support_formula']=='F1 AND F2')
    check('F1 captures subset-versus-domain inquiry','subset of justice' in con['facets'][0]['facet_text'] and 'distinct moral domain' in con['facets'][0]['facet_text'])
    check('F2 retains just -> pious direction','just action' in con['facets'][1]['facet_text'] and 'pious' in con['facets'][1]['facet_text'])
    check('No mutable approval/freeze fields in draft JSON',not any(x in con for x in ('approval_status','review_status','freeze_status','signed_by','owner_approval','human_signoff_status')))
    check('Development-set-informed provenance truthful',con['provenance']['development_exposure']=='DEVELOPMENT_SET_INFORMED' and con['provenance']['eligible_as_held_out_validation_evidence'] is False)
    check('Global deterministic six-label vocabulary',policy['semantic_labels']==['DIRECT_SUPPORT','QUALIFIED_SUPPORT','CONTEXT_REQUIRED','CHALLENGES','RELATED_ONLY','NO_SUPPORT'])
    check('Global deterministic aggregation and no LLM override',policy['deterministic_aggregation']['final_label_source']=='DETERMINISTIC_CODE_ONLY' and policy['deterministic_aggregation']['llm_may_not_override_final_label'] is True)
    check('Global precedence exactly frozen',policy['deterministic_aggregation']['precedence']==['CONTEXT_REQUIRED','CHALLENGES','DIRECT_SUPPORT','QUALIFIED_SUPPORT','RELATED_ONLY','NO_SUPPORT'])
    check('Exactly six frozen context reason codes',len(policy['context_policy']['reason_codes'])==6 and len(set(policy['context_policy']['reason_codes']))==6)
    check('CONTEXT_REQUIRED requires one reason and empty facets',policy['context_policy']['record_invariants']['when_CONTEXT_REQUIRED']['context_reason_code']=='EXACTLY_ONE_VALID_REASON_CODE' and policy['context_policy']['record_invariants']['when_CONTEXT_REQUIRED']['facet_judgments']=='EMPTY_LIST')
    check('Exact authorized evidence span for support',policy['evidence_policy']['SUPPORTED']['evidence_span']=='REQUIRED_EXACT_LITERAL_SUBSTRING' and policy['evidence_policy']['authorized_context_only'] is True)
    check('Shared literal span must independently establish each facet', 'independently' in policy['evidence_policy']['same_span_multiple_facets'])
    check('Global C0/C1/C2 escalation states',policy['context_policy']['levels']==['C0','C1','C2'] and set(policy['workflow_policy']['states'])=={'RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW'})
    check('Human review not a semantic label',policy['workflow_policy']['human_review_is_semantic_label'] is False)
    check('Freeze status external to JSON by policy',policy['freeze_and_versioning_policy']['approval_state_is_external_to_hashed_json'] is True)

    cases=0
    for states in itertools.product(['SUPPORTED','NOT_ESTABLISHED'],repeat=2):
        for challenged in ('ABSENT','PRESENT'):
            if challenged=='PRESENT':
                expected='CHALLENGES'
                assert aggregate(states,challenge=challenged)==expected
                cases+=1
            elif states==('SUPPORTED','SUPPORTED'):
                assert aggregate(states)=='DIRECT_SUPPORT';cases+=1
            elif 'SUPPORTED' in states:
                assert aggregate(states)=='QUALIFIED_SUPPORT';cases+=1
            else:
                for rel,exp in [('RELATED','RELATED_ONLY'),('UNRELATED','NO_SUPPORT')]:
                    assert aggregate(states,relevance=rel)==exp;cases+=1
    for reason in policy['context_policy']['reason_codes']:
        for level in ('C0','C1','C2'):
            assert aggregate([],context='CONTEXT_REQUIRED')=='CONTEXT_REQUIRED'
            assert workflow('CONTEXT_REQUIRED',level) in ('CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW')
            cases+=1
    check('Synthetic inquiry aggregation/context precedence',cases==27)
    workflow_cases=[('CONTEXT_REQUIRED','C0',False,'CONTEXT_ESCALATION_REQUIRED'),('CONTEXT_REQUIRED','C1',False,'CONTEXT_ESCALATION_REQUIRED'),('CONTEXT_REQUIRED','C2',False,'HUMAN_REVIEW'),('DIRECT_SUPPORT','C0',False,'RESOLVED'),('QUALIFIED_SUPPORT','C1',False,'RESOLVED'),('RELATED_ONLY','C2',False,'RESOLVED'),('DIRECT_SUPPORT','C0',True,'HUMAN_REVIEW')]
    for lab,level,unresolved,expected in workflow_cases:
        assert workflow(lab,level,unresolved)==expected
    check('Synthetic workflow transitions',len(workflow_cases)==7)
    fails=[label for label,good in CHECKS if not good]
    print('\nSUMMARY: %s; %d/%d structural checks; %d inquiry/context cases; %d workflow cases' % ('PASS' if not fails else 'FAIL',len(CHECKS)-len(fails),len(CHECKS),cases,len(workflow_cases)))
    print('SCOPE: DRAFT reference/schema/policy checks only; NO semantic acceptance, passage validation or freeze. Files unchanged.')
    return int(bool(fails))

if __name__=='__main__':
    try: sys.exit(main())
    except (OSError,ValueError,KeyError,AssertionError,TypeError,IndexError,json.JSONDecodeError) as exc:
        print('FAIL: required input, schema or synthetic-test issue:',type(exc).__name__,str(exc),file=sys.stderr)
        sys.exit(2)
