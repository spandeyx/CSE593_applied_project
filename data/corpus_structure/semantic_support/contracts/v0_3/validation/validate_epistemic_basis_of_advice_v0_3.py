#!/usr/bin/env python3
"""P1A v0.5.3 Epistemic Basis of Advice v0.3: read-only Step 3 validator.

Verifies exact-byte inputs, frozen v0.3 policy compatibility, accepted definition,
PROPOSITION aggregation (including facet-level CHALLENGED), context/evidence/output
invariants, and reproducibility between Mac and SOL reports.

Synthetic inputs are logic probes, NOT adjudications of actual Platonic passages.
No network, third-party libraries, Git or modification of reviewed/frozen inputs.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # .../contracts/v0_3
V = ROOT / 'validation' / 'epistemic_basis_of_advice_v0_3'
THEMES = ROOT / 'themes'
THEME_DIR = THEMES / 'epistemic_basis_of_advice'
CANDIDATE = THEME_DIR / 'p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json'
WORKSHEET = THEME_DIR / 'epistemic_basis_of_advice_manual_facet_calibration_v0_1.md'
POLICY = ROOT / 'policy' / 'p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
RHETORIC = THEMES / 'rhetoric_vs_other_arts_in_function_and_scope' / 'p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json'
WISDOM = THEMES / 'the_nature_of_human_wisdom' / 'p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json'
V04 = V / 'source_basis' / 'p1a_theme_candidates_v0.4_smoke.jsonl'
V05 = V / 'source_basis' / 'p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl'
CANONICAL_DIR = ROOT.parents[2] / 'themes' / 'candidates'  # .../data/corpus_structure/themes/candidates

PINS = {
    'policy': 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d',
    'rhetoric': '16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674',
    'wisdom': '8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8',
    'epistemic': '3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286',
    'v04': '45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1',
    'v05': 'c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a',
}
ARTIFACTS = {'policy': POLICY, 'rhetoric': RHETORIC, 'wisdom': WISDOM,
             'epistemic': CANDIDATE, 'v04': V04, 'v05': V05, 'worksheet': WORKSHEET,
             'canonical_v04': CANONICAL_DIR / V04.name,
             'canonical_v05': CANONICAL_DIR / V05.name}
CANDIDATE_ID = 'plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_02'
DEFINITION = 'The requirement that sound judgment in matters of education and character must be grounded in personal knowledge, not mere opinion or majority consensus.'
FACETS = {
    'F1': {
        'decision_scope': 'PERSONAL_KNOWLEDGE_GROUNDS_SOUND_JUDGMENT',
        'facet_text': "Sound judgment in matters of education and character must be grounded in the judging or advising person's own relevant knowledge.",
        'review_note': 'The requirement is about a basis for sound judgment, not a merely descriptive claim that someone possesses knowledge. Personal knowledge denotes knowledge actually possessed by the person judging or advising; it does not automatically require firsthand sensory experience, a formal qualification, or knowledge of every topic. A bare mention of education, character, skill, or knowledge is insufficient.'},
    'F2': {
        'decision_scope': 'MERE_OPINION_INSUFFICIENT',
        'facet_text': 'Mere opinion, without adequate relevant knowledge, is insufficient as the basis for sound judgment in matters of education and character.',
        'review_note': 'An explicit epistemic contrast or equivalent inference grounded in authorized text is necessary. The presence of opinion in discussion is not itself a violation, and the facet does not require that every opinion be false or useless. To mark CHALLENGED, the passage must affirmatively make mere opinion sufficient for sound judgment in the specified domain.'},
    'F3': {
        'decision_scope': 'MAJORITY_CONSENSUS_INSUFFICIENT',
        'facet_text': 'Majority consensus or numerical agreement, without adequate relevant knowledge, is insufficient as the basis for sound judgment in matters of education and character.',
        'review_note': "The facet distinguishes agreement by numbers from knowledge-grounded judgment. A passage reporting that many people agree is not by itself support or contradiction. Explicitly endorsing the majority's agreement as a sufficient substitute for relevant knowledge can challenge this facet; acknowledging that knowledgeable people may agree does not."},
}
REASONS = ('ANAPHORA_DEIXIS','ELLIPTICAL_REPLY','ARGUMENT_DEPENDENCY',
           'SPEAKER_QUOTATION_AMBIGUITY','CHUNK_BOUNDARY_TRUNCATION','LOCAL_DISCOURSE_DEPENDENCY')
LABELS = ('DIRECT_SUPPORT','QUALIFIED_SUPPORT','CONTEXT_REQUIRED','CHALLENGES','RELATED_ONLY','NO_SUPPORT')
STATES = ('SUPPORTED','CHALLENGED','NOT_ESTABLISHED')
FORBIDDEN_MUTABLE_KEYS = frozenset({'contract_state','freeze_status','approval_status','human_signoff_status','approval_and_freeze'})


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def json_file(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def jsonl_file(path: Path):
    return [json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]


def clean_manifest(path: Path, expected_name: str, actual_digest: str) -> bool:
    if not path.is_file():
        return False
    line = path.read_text(encoding='utf-8').strip()
    match = re.fullmatch(r'([0-9a-f]{64})\s+\*?([^\s]+)', line)
    return bool(match and match.group(1) == actual_digest and match.group(2) == expected_name)


def has_status_keys(obj) -> bool:
    if isinstance(obj, dict):
        return any(k in FORBIDDEN_MUTABLE_KEYS or has_status_keys(v) for k,v in obj.items())
    if isinstance(obj, list):
        return any(has_status_keys(v) for v in obj)
    return False


def aggregate(theme_type: str, context: str, obligations: tuple[str, ...], challenge: str | None, relevance: str | None) -> str:
    """Small independent implementation of the frozen policy's deterministic precedence."""
    if context == 'CONTEXT_REQUIRED': return 'CONTEXT_REQUIRED'
    if theme_type not in ('INQUIRY','PROPOSITION') or context != 'SUFFICIENT':
        raise ValueError('Invalid theme type or context')
    if challenge == 'PRESENT' or (theme_type == 'PROPOSITION' and 'CHALLENGED' in obligations):
        return 'CHALLENGES'
    supported = obligations.count('SUPPORTED')
    if supported == len(obligations) and obligations: return 'DIRECT_SUPPORT'
    if supported: return 'QUALIFIED_SUPPORT'
    if relevance == 'RELATED': return 'RELATED_ONLY'
    if relevance == 'UNRELATED': return 'NO_SUPPORT'
    raise ValueError('No decisive support and no relevance decision')


def one_of(theme_type: str, states: list[str]) -> str:
    if 'SUPPORTED' in states: return 'SUPPORTED'
    if theme_type == 'PROPOSITION' and states and all(s == 'CHALLENGED' for s in states):
        return 'CHALLENGED'
    return 'NOT_ESTABLISHED'


def workflow(level: str, label: str, unresolved: bool = False) -> str:
    if unresolved: return 'HUMAN_REVIEW'
    if label == 'CONTEXT_REQUIRED':
        return 'HUMAN_REVIEW' if level == 'C2' else 'CONTEXT_ESCALATION_REQUIRED'
    return 'RESOLVED'


def synthetic_context() -> str:
    return '; '.join(f'synthetic {fid} {status} evidence' for fid in FACETS for status in ('SUPPORTED','CHALLENGED')) + '; synthetic theme challenge evidence'


def make_row(statuses=(), *, level='C0', challenge='ABSENT', relevance=None, reason=None,
             policy_hash=PINS['policy'], contract_hash=PINS['epistemic']):
    if reason is not None:
        state = 'CONTEXT_REQUIRED'
        facets, challenge, relevance = [], None, None
    else:
        state = aggregate('PROPOSITION','SUFFICIENT',tuple(statuses),challenge,relevance)
        facets = [{'facet_id':fid, 'relation':rel,
                   'evidence_span': f'synthetic {fid} {rel} evidence' if rel in ('SUPPORTED','CHALLENGED') else None}
                  for fid,rel in zip(FACETS,statuses)]
    return {
        'item_id': 'synthetic_epistemic_unit_test',
        'theme_id': 'epistemic_basis_of_advice',
        'theme_contract_sha256': contract_hash,
        'global_policy_sha256': policy_hash,
        'context_level': level,
        'context_sufficiency': 'CONTEXT_REQUIRED' if reason is not None else 'SUFFICIENT',
        'context_reason_code': reason,
        'facet_judgments': facets,
        'theme_level_challenge': challenge,
        'theme_level_challenge_target': 'proposition as a whole' if challenge=='PRESENT' else None,
        'theme_level_challenge_evidence_span': 'synthetic theme challenge evidence' if challenge=='PRESENT' else None,
        'theme_relevance': relevance,
        'final_label': state,
        'workflow_state': workflow(level,state)
    }


def validate_record(row: dict, source: str) -> list[str]:
    """Structural output validator; literal substring checks cannot prove semantic entailment."""
    errors = []
    fields = {'item_id','theme_id','theme_contract_sha256','global_policy_sha256','context_level',
              'context_sufficiency','context_reason_code','facet_judgments','theme_level_challenge',
              'theme_level_challenge_target','theme_level_challenge_evidence_span','theme_relevance',
              'final_label','workflow_state'}
    if not isinstance(row, dict) or not fields.issubset(row):
        return ['missing required output fields']
    if not isinstance(row['item_id'],str) or not row['item_id'].strip(): errors.append('invalid item_id')
    if row['theme_id'] != 'epistemic_basis_of_advice': errors.append('incorrect theme ID')
    if row['theme_contract_sha256'] != PINS['epistemic']: errors.append('incorrect contract hash')
    if row['global_policy_sha256'] != PINS['policy']: errors.append('incorrect global-policy hash')
    level = row['context_level']
    if level not in ('C0','C1','C2'): errors.append('invalid context level')
    context = row['context_sufficiency']
    if context not in ('SUFFICIENT','CONTEXT_REQUIRED'): return errors+['invalid context sufficiency']
    if row['final_label'] not in LABELS: errors.append('invalid final label')
    if row['workflow_state'] not in ('RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW'):
        errors.append('invalid workflow state')
    if context == 'CONTEXT_REQUIRED':
        if row['context_reason_code'] not in REASONS: errors.append('invalid context reason code')
        gated = {'facet_judgments':[], 'theme_level_challenge':None, 'theme_level_challenge_target':None,
                 'theme_level_challenge_evidence_span':None,'theme_relevance':None}
        for key,required in gated.items():
            if row[key] != required: errors.append('context gate violation: '+key)
        if row['final_label'] != 'CONTEXT_REQUIRED': errors.append('incorrect gated label')
    else:
        if row['context_reason_code'] is not None: errors.append('context reason must be null when sufficient')
        facets = row['facet_judgments']
        if not isinstance(facets,list) or len(facets) != 3:
            return errors+['exactly three facet judgments required']
        if not all(isinstance(f,dict) and {'facet_id','relation','evidence_span'}<=f.keys() for f in facets):
            return errors+['malformed facet judgment']
        ids = [f['facet_id'] for f in facets]
        if set(ids) != set(FACETS) or len(set(ids)) != 3:
            errors.append('facet IDs must be F1, F2, F3 exactly once')
        statuses = []
        for facet in facets:
            rel,span = facet['relation'],facet['evidence_span']
            if rel not in STATES: errors.append('invalid PROPOSITION facet relation')
            elif rel in ('SUPPORTED','CHALLENGED'):
                if not isinstance(span,str) or not span or span not in source:
                    errors.append(rel+' must cite exact authorized literal span')
            elif span is not None: errors.append('NOT_ESTABLISHED span must be null')
            statuses.append(rel)
        challenge = row['theme_level_challenge']
        if challenge not in ('PRESENT','ABSENT'): errors.append('invalid theme-level challenge flag')
        if challenge == 'PRESENT':
            target, span = row['theme_level_challenge_target'], row['theme_level_challenge_evidence_span']
            if not isinstance(target,str) or not target.strip(): errors.append('PRESENT requires challenged target')
            if not isinstance(span,str) or not span or span not in source:
                errors.append('PRESENT requires exact literal theme-challenge span')
        elif challenge == 'ABSENT':
            if row['theme_level_challenge_target'] is not None or row['theme_level_challenge_evidence_span'] is not None:
                errors.append('ABSENT requires null target and span')
        if all(s in STATES for s in statuses) and challenge in ('PRESENT','ABSENT'):
            has_challenge = challenge == 'PRESENT' or 'CHALLENGED' in statuses
            has_support = 'SUPPORTED' in statuses
            relevance = row['theme_relevance']
            if has_challenge or has_support:
                if relevance is not None: errors.append('relevance must be null with challenge or support')
            elif relevance not in ('RELATED','UNRELATED'):
                errors.append('relevance required when zero decisive support/challenge')
            try:
                expected = aggregate('PROPOSITION','SUFFICIENT',tuple(statuses),challenge,relevance)
                if row['final_label'] != expected: errors.append('label contradicts deterministic aggregation')
            except ValueError:
                errors.append('incomplete deterministic inputs')
    if level in ('C0','C1','C2') and row['final_label'] in LABELS:
        if row['workflow_state'] != workflow(level,row['final_label']):
            errors.append('incorrect standard workflow transition')
    return errors


def compare_reports(own_path: Path, other_path: Path) -> int:
    try:
        a,b=json_file(own_path),json_file(other_path)
    except (OSError, ValueError) as exc:
        print('CROSS-MACHINE RESULT: FAIL; could not load report:',exc,file=sys.stderr)
        return 2
    keys = ('validation_status','sha256','validator_sha256','check_counts','test_counts','failed_checks','contract_definition','check_names')
    diffs = [k for k in keys if a.get(k) != b.get(k) or k not in a or k not in b]
    result = a.get('validation_status') == b.get('validation_status') == 'PASS' and not diffs
    print('Local report:',own_path)
    print('Other report:',other_path)
    for key in keys: print(('DIFF' if key in diffs else 'MATCH')+': '+key)
    print('CROSS-MACHINE RESULT:', 'PASS' if result else 'FAIL')
    return 0 if result else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',choices=('local','sol'),default='local',help='Report suffix; does not authenticate machine identity')
    parser.add_argument('--compare',type=Path,help='Compare existing reports without rerunning validation')
    args = parser.parse_args()
    own_report=V/('results_'+args.tag+'.json')
    if args.compare:
        return compare_reports(own_report,args.compare)

    checks=[]
    counts={'global_aggregation':0,'global_one_of':0,'workflow':0,
            'epistemic_aggregation':0,'epistemic_context':0,
            'record_positive':0,'record_rejections':0}
    def check(name,condition,detail=''):
        checks.append({'name':name,'status':'PASS' if bool(condition) else 'FAIL','detail':str(detail)})

    loaded={}; actual={}
    for key,path in ARTIFACTS.items():
        present=path.is_file()
        check('required input file '+key,present,str(path) if not present else '')
        if not present: continue
        try:
            actual[key]=sha256(path)
            if key in ('policy','rhetoric','wisdom','epistemic','v04','v05'):
                check('pinned exact SHA256 '+key,actual[key] == PINS[key],actual[key])
            elif key in ('canonical_v04','canonical_v05'):
                source_key=key.split('_')[1]
                check('canonical source exact SHA256 '+key,actual[key] == PINS[source_key],actual[key])
            if path.suffix == '.json': loaded[key]=json_file(path)
            if path.suffix == '.jsonl': loaded[key]=jsonl_file(path)
            if path.suffix == '.md': loaded[key]=path.read_text(encoding='utf-8')
        except (OSError, UnicodeError, ValueError) as exc:
            check('read/parse input '+key,False,str(exc))

    for key,path in [('policy',POLICY),('rhetoric',RHETORIC),('wisdom',WISDOM),('epistemic',CANDIDATE)]:
        check('checksum manifest '+key,
              key in actual and clean_manifest(path.with_suffix('.sha256'),path.name,actual[key]))
    check('canonical v0.4 matches embedded source snapshot',actual.get('canonical_v04') is not None and actual.get('canonical_v04')==actual.get('v04'))
    check('canonical v0.5 matches embedded source snapshot',actual.get('canonical_v05') is not None and actual.get('canonical_v05')==actual.get('v05'))

    pol=loaded.get('policy',{}); c=loaded.get('epistemic',{}); rhetoric=loaded.get('rhetoric',{});wisdom=loaded.get('wisdom',{})
    check('global v0.3 policy identity',pol.get('schema_name')=='P1A_Evidence_v0.5.3_GlobalSemanticVerificationPolicy'
          and pol.get('schema_version')=='v0.3' and pol.get('policy_id')=='P1A_v0.5.3_global_semantic_verification')
    check('frozen label vocabulary',pol.get('semantic_labels')==list(LABELS))
    check('PROPOSITION facet statuses exactly',pol.get('theme_types',{}).get('PROPOSITION',{}).get('facet_relations')==list(STATES))
    check('INQUIRY facet statuses remain restricted',pol.get('theme_types',{}).get('INQUIRY',{}).get('facet_relations')==['SUPPORTED','NOT_ESTABLISHED'])
    check('facet-level PROPOSITION challenges enabled',pol.get('challenge_policy',{}).get('PROPOSITION',{}).get('facet_level_CHALLENGED_allowed') is True)
    check('frozen context levels/reason codes',pol.get('context_policy',{}).get('levels')==['C0','C1','C2'] and
          pol.get('context_policy',{}).get('reason_codes')==list(REASONS))
    check('frozen context gate invariants',pol.get('context_policy',{}).get('record_invariants',{}).get('when_CONTEXT_REQUIRED',{}).get('facet_judgments')=='EMPTY_LIST'
          and pol.get('context_policy',{}).get('record_invariants',{}).get('when_CONTEXT_REQUIRED',{}).get('context_reason_code')=='EXACTLY_ONE_VALID_REASON_CODE')
    check('exact evidence spans for support and challenge',all(pol.get('evidence_policy',{}).get(k,{}).get('evidence_span')=='REQUIRED_EXACT_LITERAL_SUBSTRING' for k in ('SUPPORTED','CHALLENGED')))
    check('frozen precedence',pol.get('deterministic_aggregation',{}).get('precedence')==['CONTEXT_REQUIRED','CHALLENGES','DIRECT_SUPPORT','QUALIFIED_SUPPORT','RELATED_ONLY','NO_SUPPORT'])
    check('frozen PROPOSITION challenge condition',pol.get('challenge_policy',{}).get('PROPOSITION',{}).get('final_CHALLENGES_condition')=='theme_level_challenge == PRESENT OR any decisive obligation == CHALLENGED')
    check('deterministic labels only',pol.get('deterministic_aggregation',{}).get('final_label_source')=='DETERMINISTIC_CODE_ONLY'
          and pol.get('deterministic_aggregation',{}).get('llm_may_not_override_final_label') is True)
    check('frozen workflow states',pol.get('workflow_policy',{}).get('states')==['RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW'])
    check('freeze state external to JSON',pol.get('freeze_and_versioning_policy',{}).get('approval_state_is_external_to_hashed_json') is True
          and not any(has_status_keys(x) for x in (pol,c,rhetoric,wisdom)))
    check('frozen rhetoric and wisdom refer to frozen policy',all(x.get('global_policy_reference',{}).get('policy_sha256')==PINS['policy'] for x in (rhetoric,wisdom)))
    ref=c.get('global_policy_reference',{})
    check('candidate refers to correct pinned policy',ref.get('policy_sha256')==PINS['policy'] and ref.get('policy_version')=='v0.3'
          and ref.get('policy_id')==pol.get('policy_id') and ref.get('policy_file')==POLICY.name)
    check('contract identity/version/type',c.get('schema_name')=='P1A_Evidence_v0.5.3_ThemeFacetContract'
          and c.get('schema_version')=='v0.3' and c.get('theme_id')=='epistemic_basis_of_advice'
          and c.get('theme_label')=='epistemic_basis_of_advice' and c.get('theme_type')=='PROPOSITION')
    check('definition exactly preserved',c.get('frozen_definition')==DEFINITION)
    src=c.get('source_candidate_reference',{})
    check('candidate provenance IDs/status',src.get('candidate_id')==CANDIDATE_ID and src.get('source_id')=='plato_laches_jowett_gutenberg_1584'
          and src.get('work')=='Laches' and src.get('candidate_record_review_status')=='UNREVIEWED'
          and src.get('candidate_record_structural_validation')=='STRUCTURALLY_VALID')
    check('candidate source references exact hashes/filenames',src.get('candidate_file_sha256')==PINS['v04']
          and src.get('refined_candidate_file_sha256')==PINS['v05']
          and Path(src.get('candidate_file','')).name==V04.name
          and Path(src.get('refined_candidate_file','')).name==V05.name)
    for key in ('v04','v05'):
        rows=loaded.get(key,[])
        matches=[r for r in rows if r.get('candidate_id')==CANDIDATE_ID] if isinstance(rows,list) else []
        check('unique original candidate in '+key,len(matches)==1)
        if len(matches)==1:
            r=matches[0]
            check('candidate identity and definition in '+key,r.get('candidate_definition')==DEFINITION and
                  r.get('candidate_theme_label')=='epistemic_basis_of_advice' and r.get('work')=='Laches'
                  and r.get('source_id')=='plato_laches_jowett_gutenberg_1584')
            check('candidate source remains unreviewed/structurally valid '+key,r.get('review_status')=='UNREVIEWED'
                  and r.get('structural_validation')=='STRUCTURALLY_VALID')
    check('exactly three required facets F1-F3 in stable order',[(f.get('facet_id'),f.get('facet_role')) for f in c.get('facets',[]) if isinstance(f,dict)]
          ==[('F1','REQUIRED'),('F2','REQUIRED'),('F3','REQUIRED')])
    fmap={f.get('facet_id'):f for f in c.get('facets',[]) if isinstance(f,dict)}
    for fid,values in FACETS.items():
        check('accepted facet wording and boundary '+fid,all(fmap.get(fid,{}).get(k)==v for k,v in values.items()))
    check('no ONE_OF or nondecisive obligations',c.get('alternative_groups')==[] and c.get('nondecisive_facets')==[])
    check('exact three decisive obligations',c.get('decisive_obligations')==[
        {'obligation_id':'O1','type':'FACET','reference':'F1'},
        {'obligation_id':'O2','type':'FACET','reference':'F2'},
        {'obligation_id':'O3','type':'FACET','reference':'F3'}])
    check('strict F1 AND F2 AND F3 formula',c.get('direct_support_formula')=='F1 AND F2 AND F3')
    p=c.get('provenance',{})
    check('development-informed provenance truthful',p.get('development_exposure')=='DEVELOPMENT_SET_INFORMED'
          and p.get('eligible_as_held_out_validation_evidence') is False
          and p.get('prior_project_exposure_to_theme_passages_or_judgments') is True)
    rev=c.get('review_basis',{})
    check('review basis metadata',rev.get('worksheet')==WORKSHEET.name and rev.get('worksheet_decision')=='ACCEPT_DRAFT_AS_WRITTEN'
          and rev.get('worksheet_review_date_as_recorded')=='20-11-2026' and rev.get('implemented_revisions')==[])
    ws=loaded.get('worksheet','')
    check('manual worksheet exact definition and source ID',DEFINITION in ws and CANDIDATE_ID in ws)
    check('manual worksheet reviewed outcome/date', '**Current decision:** `ACCEPT_DRAFT_AS_WRITTEN`' in ws
          and '**Review date (record as actually reviewed):** `20-11-2026`' in ws)
    check('manual worksheet no longer marked pending', 'HUMAN REVIEW COMPLETED' in ws
          and 'DRAFT ACCEPTED / NOT FROZEN' in ws and 'PENDING HUMAN REVIEW' not in ws)
    check('manual worksheet original definition verified', '**Definition verified:** `[x] YES / [ ] NO`' in ws)
    policy_section = ws.split('## F. Check compatibility against immutable global policy v0.3',1)[-1].split('## G.',1)[0]
    check('manual worksheet completed eleven policy checks',len(re.findall(r'^- \[x\] ',policy_section,re.M))==11)
    check('manual worksheet facet and logic acceptance',ws.count('**Decision:** `ACCEPT`')==3
          and all(phrase in ws for phrase in ('**Decision on formula:** `ACCEPT`','**Decision on no ONE_OF group:** `ACCEPT`',
                                               '**Decision on challenge boundaries:** `ACCEPT`','**Decision on exclusions:** `ACCEPT`')))
    check('manual worksheet explicitly not a freeze', 'not freeze' in ws.lower() or 'not frozen' in ws.lower())

    # 198 global states, exactly parallel to the previous Wisdom regression harness.
    errors=[]
    for typ in ('INQUIRY','PROPOSITION'):
        counts['global_aggregation']+=1
        if aggregate(typ,'CONTEXT_REQUIRED',(),None,None)!='CONTEXT_REQUIRED':errors.append(('gate',typ))
    for statuses in itertools.product(('SUPPORTED','NOT_ESTABLISHED'),repeat=4):
        counts['global_aggregation']+=1
        if aggregate('INQUIRY','SUFFICIENT',statuses,'PRESENT',None)!='CHALLENGES':errors.append(('inquiry_theme_challenge',statuses))
        for relevance in (('RELATED','UNRELATED') if 'SUPPORTED' not in statuses else (None,)):
            counts['global_aggregation']+=1
            exp=('DIRECT_SUPPORT' if statuses.count('SUPPORTED')==4 else
                 'QUALIFIED_SUPPORT' if 'SUPPORTED' in statuses else
                 'RELATED_ONLY' if relevance=='RELATED' else 'NO_SUPPORT')
            if aggregate('INQUIRY','SUFFICIENT',statuses,'ABSENT',relevance)!=exp:errors.append(('inquiry',statuses))
    for statuses in itertools.product(STATES,repeat=4):
        counts['global_aggregation']+=1
        if aggregate('PROPOSITION','SUFFICIENT',statuses,'PRESENT',None)!='CHALLENGES':errors.append(('proposition_theme_challenge',statuses))
        for relevance in (('RELATED','UNRELATED') if all(s=='NOT_ESTABLISHED' for s in statuses) else (None,)):
            counts['global_aggregation']+=1
            exp=('CHALLENGES' if 'CHALLENGED' in statuses else
                 'DIRECT_SUPPORT' if statuses.count('SUPPORTED')==4 else
                 'QUALIFIED_SUPPORT' if 'SUPPORTED' in statuses else
                 'RELATED_ONLY' if relevance=='RELATED' else 'NO_SUPPORT')
            if aggregate('PROPOSITION','SUFFICIENT',statuses,'ABSENT',relevance)!=exp:errors.append(('proposition',statuses))
    check('global frozen aggregation regression',not errors,f'{counts["global_aggregation"]} states; fails={len(errors)}')
    group_cases=[('INQUIRY',['SUPPORTED','NOT_ESTABLISHED'],'SUPPORTED'),
                 ('INQUIRY',['NOT_ESTABLISHED','NOT_ESTABLISHED'],'NOT_ESTABLISHED'),
                 ('PROPOSITION',['SUPPORTED','CHALLENGED'],'SUPPORTED'),
                 ('PROPOSITION',['CHALLENGED','CHALLENGED'],'CHALLENGED'),
                 ('PROPOSITION',['CHALLENGED','NOT_ESTABLISHED'],'NOT_ESTABLISHED'),
                 ('PROPOSITION',['NOT_ESTABLISHED','NOT_ESTABLISHED'],'NOT_ESTABLISHED')]
    group_errors=[]
    for typ,states,exp in group_cases:
        counts['global_one_of']+=1
        if one_of(typ,states)!=exp:group_errors.append((typ,states))
    check('ONE_OF policy regression; candidate uses none',not group_errors,f'{counts["global_one_of"]} cases')
    wf_cases=[('C0','CONTEXT_REQUIRED',False,'CONTEXT_ESCALATION_REQUIRED'),
              ('C1','CONTEXT_REQUIRED',False,'CONTEXT_ESCALATION_REQUIRED'),
              ('C2','CONTEXT_REQUIRED',False,'HUMAN_REVIEW'),
              ('C0','DIRECT_SUPPORT',False,'RESOLVED'),('C1','QUALIFIED_SUPPORT',False,'RESOLVED'),
              ('C2','NO_SUPPORT',False,'RESOLVED'),('C1','DIRECT_SUPPORT',True,'HUMAN_REVIEW')]
    wf_errors=[]
    for level,label,unresolved,exp in wf_cases:
        counts['workflow']+=1
        if workflow(level,label,unresolved)!=exp:wf_errors.append((level,label,unresolved))
    check('workflow transitions regression',not wf_errors,f'{counts["workflow"]} cases')

    positive_errors=[]; prop_errors=[]
    for statuses in itertools.product(STATES,repeat=3):
        for challenge in ('ABSENT','PRESENT'):
            rels=('RELATED','UNRELATED') if (challenge=='ABSENT' and all(s=='NOT_ESTABLISHED' for s in statuses)) else (None,)
            for relevance in rels:
                counts['epistemic_aggregation']+=1
                expected=('CHALLENGES' if challenge=='PRESENT' or 'CHALLENGED' in statuses else
                          'DIRECT_SUPPORT' if all(s=='SUPPORTED' for s in statuses) else
                          'QUALIFIED_SUPPORT' if 'SUPPORTED' in statuses else
                          'RELATED_ONLY' if relevance=='RELATED' else 'NO_SUPPORT')
                got=aggregate('PROPOSITION','SUFFICIENT',statuses,challenge,relevance)
                if got!=expected:prop_errors.append((statuses,challenge,relevance,expected,got))
                row=make_row(statuses,challenge=challenge,relevance=relevance)
                counts['record_positive']+=1
                problems=validate_record(row,synthetic_context())
                if problems:positive_errors.append((statuses,challenge,relevance,problems))
    check('complete three-facet PROPOSITION aggregation',not prop_errors,f'{counts["epistemic_aggregation"]} states; failures={len(prop_errors)}')
    ctx_errors=[]
    for level,reason in itertools.product(('C0','C1','C2'),REASONS):
        counts['epistemic_context']+=1
        row=make_row(level=level,reason=reason)
        if row['final_label']!='CONTEXT_REQUIRED' or row['workflow_state']!=workflow(level,'CONTEXT_REQUIRED'):
            ctx_errors.append((level,reason))
        counts['record_positive']+=1
        problems=validate_record(row,synthetic_context())
        if problems:positive_errors.append((level,reason,problems))
    check('context gate at C0/C1/C2 for six frozen reason codes',not ctx_errors,f'{counts["epistemic_context"]} cases')
    check('valid synthetic output records accepted',not positive_errors,f'{counts["record_positive"]} cases; failures={len(positive_errors)}')

    bad=[]
    good=make_row(('SUPPORTED',)*3)
    def mutate(name,base,edit):
        r=copy.deepcopy(base);edit(r);bad.append((name,r))
    mutate('missing required field',good,lambda r:r.pop('context_reason_code'))
    mutate('blank item',good,lambda r:r.__setitem__('item_id',''))
    mutate('wrong theme',good,lambda r:r.__setitem__('theme_id','wrong'))
    mutate('wrong policy hash',good,lambda r:r.__setitem__('global_policy_sha256','0'*64))
    mutate('wrong contract hash',good,lambda r:r.__setitem__('theme_contract_sha256','0'*64))
    mutate('invalid context level',good,lambda r:r.__setitem__('context_level','C3'))
    mutate('invalid context sufficiency',good,lambda r:r.__setitem__('context_sufficiency','MISSING'))
    mutate('unrecognized label',good,lambda r:r.__setitem__('final_label','ALMOST_SUPPORT'))
    mutate('wrong computed label',good,lambda r:r.__setitem__('final_label','QUALIFIED_SUPPORT'))
    mutate('wrong workflow',good,lambda r:r.__setitem__('workflow_state','HUMAN_REVIEW'))
    mutate('extra relevance with support',good,lambda r:r.__setitem__('theme_relevance','RELATED'))
    mutate('context reason when sufficient',good,lambda r:r.__setitem__('context_reason_code','ANAPHORA_DEIXIS'))
    mutate('missing facet',good,lambda r:r['facet_judgments'].pop())
    mutate('duplicate facet ID',good,lambda r:r['facet_judgments'][2].__setitem__('facet_id','F2'))
    mutate('unknown facet ID',good,lambda r:r['facet_judgments'][2].__setitem__('facet_id','F4'))
    mutate('invalid facet relation',good,lambda r:r['facet_judgments'][0].__setitem__('relation','SUSPECTED'))
    mutate('missing supported span',good,lambda r:r['facet_judgments'][0].__setitem__('evidence_span',None))
    mutate('fabricated supported span',good,lambda r:r['facet_judgments'][0].__setitem__('evidence_span','made-up quote'))
    mutate('missing facet evidence field',good,lambda r:r['facet_judgments'][1].pop('evidence_span'))
    mutate('invalid challenge flag',good,lambda r:r.__setitem__('theme_level_challenge','UNKNOWN'))
    mutate('ABSENT theme challenge with target',good,lambda r:r.__setitem__('theme_level_challenge_target','some target'))
    mutate('ABSENT theme challenge with evidence',good,lambda r:r.__setitem__('theme_level_challenge_evidence_span','synthetic theme challenge evidence'))
    challenged=make_row(('SUPPORTED','CHALLENGED','NOT_ESTABLISHED'))
    mutate('missing CHALLENGED facet evidence',challenged,lambda r:r['facet_judgments'][1].__setitem__('evidence_span',None))
    mutate('fabricated CHALLENGED facet evidence',challenged,lambda r:r['facet_judgments'][1].__setitem__('evidence_span','invented quote'))
    mutate('incorrect challenge precedence',challenged,lambda r:r.__setitem__('final_label','QUALIFIED_SUPPORT'))
    mutate('relevance despite facet challenge',challenged,lambda r:r.__setitem__('theme_relevance','RELATED'))
    nonest=make_row(('NOT_ESTABLISHED','SUPPORTED','SUPPORTED'))
    mutate('nonestablished facet has evidence',nonest,lambda r:r['facet_judgments'][0].__setitem__('evidence_span','synthetic F1 SUPPORTED evidence'))
    zero=make_row(('NOT_ESTABLISHED',)*3,relevance='RELATED')
    mutate('missing relevance at zero support',zero,lambda r:r.__setitem__('theme_relevance',None))
    mutate('invalid relevance at zero support',zero,lambda r:r.__setitem__('theme_relevance','UNKNOWN'))
    t=make_row(('SUPPORTED',)*3,challenge='PRESENT')
    mutate('missing theme challenge target',t,lambda r:r.__setitem__('theme_level_challenge_target',None))
    mutate('missing theme challenge evidence',t,lambda r:r.__setitem__('theme_level_challenge_evidence_span',None))
    mutate('fabricated theme challenge evidence',t,lambda r:r.__setitem__('theme_level_challenge_evidence_span','fabricated claim'))
    mutate('incorrect theme-challenge precedence',t,lambda r:r.__setitem__('final_label','DIRECT_SUPPORT'))
    ctx=make_row(level='C0',reason='ELLIPTICAL_REPLY')
    mutate('missing context reason',ctx,lambda r:r.__setitem__('context_reason_code',None))
    mutate('unknown context reason',ctx,lambda r:r.__setitem__('context_reason_code','OTHER'))
    mutate('facet judgment despite context gate',ctx,lambda r:r.__setitem__('facet_judgments',[{'facet_id':'F1'}]))
    mutate('theme challenge flag despite gate',ctx,lambda r:r.__setitem__('theme_level_challenge','ABSENT'))
    mutate('theme target despite gate',ctx,lambda r:r.__setitem__('theme_level_challenge_target','x'))
    mutate('theme evidence despite gate',ctx,lambda r:r.__setitem__('theme_level_challenge_evidence_span','synthetic theme challenge evidence'))
    mutate('theme relevance despite gate',ctx,lambda r:r.__setitem__('theme_relevance','RELATED'))
    mutate('incorrect context label',ctx,lambda r:r.__setitem__('final_label','NO_SUPPORT'))
    mutate('incorrect C0 context workflow',ctx,lambda r:r.__setitem__('workflow_state','RESOLVED'))
    ctx2=make_row(level='C2',reason='ARGUMENT_DEPENDENCY')
    mutate('incorrect C2 context workflow',ctx2,lambda r:r.__setitem__('workflow_state','CONTEXT_ESCALATION_REQUIRED'))
    rejected=[]
    for name,record in bad:
        counts['record_rejections']+=1
        if not validate_record(record,synthetic_context()):rejected.append(name)
    check('invalid synthetic output records rejected',not rejected,f'{counts["record_rejections"]} cases; missed={rejected}')

    fail=[c for c in checks if c['status']=='FAIL']
    result={
        'validation_status':'FAIL' if fail else 'PASS',
        'contract_definition':DEFINITION,
        'sha256':actual,
        'validator_sha256':sha256(Path(__file__)),
        'check_counts':{'passed':len(checks)-len(fail),'failed':len(fail),'total':len(checks)},
        'test_counts':counts,
        'check_names':[c['name'] for c in checks],
        'failed_checks':[c['name'] for c in fail],
        'checks':checks,
        'scope':'Exact-file structure/provenance; deterministic policy and synthetic record tests only. No actual passage-level semantic accuracy, LLM reliability, or freeze approval.'
    }
    V.mkdir(parents=True,exist_ok=True)
    own_report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    md=V/('report_'+args.tag+'.md')
    lines=['# P1A Evidence v0.5.3 — Epistemic Basis of Advice, Step 3 v0.3','',
           '**Result:** '+result['validation_status'],
           '**Scope:** Structural, exact-byte source integrity, frozen policy regression, synthetic PROPOSITION tests; no passage inference or freeze.','',
           '## SHA-256 fingerprints','']
    lines.extend('- '+k+': `'+v+'`' for k,v in sorted(actual.items()))
    lines+=['','**Validator SHA-256:** `'+result['validator_sha256']+'`','','## Structural checks','']
    lines.extend('- '+c['status']+' — '+c['name']+((' ('+c['detail']+')') if c['detail'] else '') for c in checks)
    lines+=['','## Deterministic and synthetic test counts','']
    lines.extend('- '+k+': '+str(v) for k,v in counts.items())
    lines+=['','## Interpretation','',
            'A PASS allows progression to separate human freeze signoff, **not automatic freezing**.' if not fail else 'FAIL: do not freeze. Correct failures and rerun on both machines.',
            'A literal substring match does NOT establish that an LLM inferred support/challenge correctly; passage-level validation remains future work.','']
    md.write_text('\n'.join(lines),encoding='utf-8')
    print('Validation:',result['validation_status'])
    print('Structural checks: {}/{} passed'.format(len(checks)-len(fail),len(checks)))
    for k,v in counts.items():print(k+':',v)
    if fail:
        print('Failed checks:')
        for c in fail:print(' -',c['name'],c['detail'])
    print('JSON report:',own_report)
    print('Markdown report:',md)
    return 1 if fail else 0

if __name__=='__main__':
    try:
        sys.exit(main())
    except Exception as ex:
        print('VALIDATION ABORTED:',type(ex).__name__,ex,file=sys.stderr)
        sys.exit(2)
