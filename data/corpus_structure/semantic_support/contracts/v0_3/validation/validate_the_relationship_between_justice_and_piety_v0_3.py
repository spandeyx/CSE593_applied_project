#!/usr/bin/env python3
"""P1A Evidence v0.5.3, Justice and Piety v0.3: read-only Step 3 validator.

Validates exact frozen references, original candidates, accepted human worksheet,
INQUIRY aggregation, context escalation, literal source-span requirements,
workflow, and Mac/SOL reproducibility. Only synthetic logic/record tests are used;
this is NOT empirical passage-level semantic evaluation or freeze approval.
No Git, network, third-party packages, or changes to contract inputs.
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

BASE = Path(__file__).resolve().parents[1]  # .../contracts/v0_3
OUT = BASE / 'validation' / 'the_relationship_between_justice_and_piety_v0_3'
THEMES = BASE / 'themes'
THEME = THEMES / 'the_relationship_between_justice_and_piety'
CONTRACT = THEME / 'p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.json'
WORKSHEET = THEME / 'the_relationship_between_justice_and_piety_manual_facet_calibration_v0_1.md'
POLICY = BASE / 'policy' / 'p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
RHETORIC = THEMES / 'rhetoric_vs_other_arts_in_function_and_scope' / 'p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json'
WISDOM = THEMES / 'the_nature_of_human_wisdom' / 'p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json'
EPISTEMIC = THEMES / 'epistemic_basis_of_advice' / 'p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json'
V04 = OUT / 'source_basis' / 'p1a_theme_candidates_v0.4_smoke.jsonl'
V05 = OUT / 'source_basis' / 'p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl'
CANONICAL = BASE.parents[2] / 'themes' / 'candidates'  # data/corpus_structure/themes/candidates

PINS = {
    'policy':'d8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d',
    'rhetoric':'16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674',
    'wisdom':'8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8',
    'epistemic':'3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286',
    'justice_piety':'4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473',
    'v04':'45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1',
    'v05':'c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a',
    'worksheet':'22dfedddffb7470f6da357298114b8f4743446afa8da0b6ddda5a7b2edec1ba4',
}
FILES = {'policy':POLICY, 'rhetoric':RHETORIC, 'wisdom':WISDOM,
         'epistemic':EPISTEMIC,'justice_piety':CONTRACT,'v04':V04,'v05':V05,
         'canonical_v04': CANONICAL/V04.name,'canonical_v05':CANONICAL/V05.name,
         'worksheet':WORKSHEET}
CANDIDATE_ID = 'plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_02'
SOURCE_ID = 'plato_euthyphro_jowett_gutenberg_1642'
THEME_ID = 'the_relationship_between_justice_and_piety'
THEME_LABEL = 'the relationship between justice and piety'
DEFINITION = 'The question of whether piety is a subset of justice or a distinct moral domain, and whether actions that are just may or may not be pious.'
FACETS = {
    'F1':{
        'decision_scope':'DOMAIN_RELATION_PIETY_AND_JUSTICE',
        'facet_text':'The inquiry asks whether piety is a subset of justice or constitutes a distinct moral domain.',
        'review_note':"Evidence must materially examine piety's domain-level relation to justice, including whether piety falls within justice or is distinguishable from it. The passage need not endorse exactly one answer or treat subset and distinctness as disjoint possibilities. A bare joint mention of piety and justice is insufficient."},
    'F2':{
        'decision_scope':'JUST_ACTION_TO_PIETY_RELATION',
        'facet_text':'The inquiry asks whether being a just action necessarily makes an action pious, or whether just actions may differ as to piety.',
        'review_note':'Evidence must materially address the action-level implication from a just action to its piety, or the possibility of just actions being pious or not. The passage need not produce separate examples of both types or settle the question. A bare claim that an act is just or pious without examining the relation is insufficient.'},
}
REASONS = ('ANAPHORA_DEIXIS','ELLIPTICAL_REPLY','ARGUMENT_DEPENDENCY',
           'SPEAKER_QUOTATION_AMBIGUITY','CHUNK_BOUNDARY_TRUNCATION','LOCAL_DISCOURSE_DEPENDENCY')
LABELS = ('DIRECT_SUPPORT','QUALIFIED_SUPPORT','CONTEXT_REQUIRED','CHALLENGES','RELATED_ONLY','NO_SUPPORT')
STATES = ('SUPPORTED','NOT_ESTABLISHED')
MUTABLE_STATUS_KEYS = frozenset({'contract_state','freeze_status','approval_status','human_signoff_status','approval_and_freeze'})
OUTPUT_FIELDS = ('item_id','theme_id','theme_contract_sha256','global_policy_sha256',
                 'context_level','context_sufficiency','context_reason_code','facet_judgments',
                 'theme_level_challenge','theme_level_challenge_target','theme_level_challenge_evidence_span',
                 'theme_relevance','final_label','workflow_state')


def sha(path:Path)->str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path:Path):
    return json.loads(path.read_text(encoding='utf-8'))


def load_jsonl(path:Path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def manifest_valid(path:Path,filename:str,digest:str)->bool:
    if not path.is_file():return False
    content=path.read_text(encoding='utf-8').strip()
    match=re.fullmatch(r'([0-9a-f]{64})\s+\*?([^\s]+)',content)
    return bool(match and match.group(1)==digest and match.group(2)==filename)


def has_status_fields(obj)->bool:
    if isinstance(obj,dict):return any(k in MUTABLE_STATUS_KEYS or has_status_fields(v) for k,v in obj.items())
    if isinstance(obj,list):return any(has_status_fields(v) for v in obj)
    return False


def aggregate(theme_type:str,context:str,obligations:tuple[str,...],challenge:str|None,relevance:str|None)->str:
    """Small independent implementation of the pinned policy's label precedence."""
    if context == 'CONTEXT_REQUIRED':return 'CONTEXT_REQUIRED'
    if context != 'SUFFICIENT' or theme_type not in ('INQUIRY','PROPOSITION'):
        raise ValueError('unknown context or theme type')
    if challenge == 'PRESENT' or (theme_type=='PROPOSITION' and 'CHALLENGED' in obligations):
        return 'CHALLENGES'
    supported=obligations.count('SUPPORTED')
    if obligations and supported==len(obligations):return 'DIRECT_SUPPORT'
    if supported:return 'QUALIFIED_SUPPORT'
    if relevance=='RELATED':return 'RELATED_ONLY'
    if relevance=='UNRELATED':return 'NO_SUPPORT'
    raise ValueError('missing relevance for no decisive support')


def one_of(typ:str,statuses:list[str])->str:
    if 'SUPPORTED' in statuses:return 'SUPPORTED'
    if typ=='PROPOSITION' and statuses and all(v=='CHALLENGED' for v in statuses):return 'CHALLENGED'
    return 'NOT_ESTABLISHED'


def workflow(level:str,label:str,unresolved=False)->str:
    if unresolved:return 'HUMAN_REVIEW'
    if label=='CONTEXT_REQUIRED':
        return 'HUMAN_REVIEW' if level=='C2' else 'CONTEXT_ESCALATION_REQUIRED'
    return 'RESOLVED'


def sample_context()->str:
    return 'synthetic F1 supported span; synthetic F2 supported span; synthetic inquiry framing challenge span'


def make_row(statuses=(),*,level='C0',challenge='ABSENT',relevance=None,reason=None,
             policy_hash=PINS['policy'],contract_hash=PINS['justice_piety']):
    if reason is not None:
        label='CONTEXT_REQUIRED';facets=[];challenge=None;relevance=None
    else:
        label=aggregate('INQUIRY','SUFFICIENT',tuple(statuses),challenge,relevance)
        facets=[{'facet_id':fid,'relation':rel,
                 'evidence_span':f'synthetic {fid} supported span' if rel=='SUPPORTED' else None}
                for fid,rel in zip(FACETS,statuses)]
    return {'item_id':'synthetic_justice_piety_case','theme_id':THEME_ID,
            'theme_contract_sha256':contract_hash,'global_policy_sha256':policy_hash,
            'context_level':level,'context_sufficiency':'CONTEXT_REQUIRED' if reason else 'SUFFICIENT',
            'context_reason_code':reason,'facet_judgments':facets,
            'theme_level_challenge':challenge,
            'theme_level_challenge_target':'necessary inquiry framing' if challenge=='PRESENT' else None,
            'theme_level_challenge_evidence_span':'synthetic inquiry framing challenge span' if challenge=='PRESENT' else None,
            'theme_relevance':relevance,'final_label':label,'workflow_state':workflow(level,label)}


def validate_record(row:dict,source:str)->list[str]:
    """Validate structural/legal label invariants; cannot prove philosophical entailment."""
    errors=[]
    if not isinstance(row,dict) or not set(OUTPUT_FIELDS).issubset(row):
        return ['missing required output record fields']
    if not isinstance(row['item_id'],str) or not row['item_id'].strip():errors.append('invalid item_id')
    if row['theme_id']!=THEME_ID:errors.append('incorrect theme ID')
    if row['theme_contract_sha256']!=PINS['justice_piety']:errors.append('incorrect contract SHA')
    if row['global_policy_sha256']!=PINS['policy']:errors.append('incorrect policy SHA')
    level=row['context_level']
    if level not in ('C0','C1','C2'):errors.append('invalid context level')
    state=row['context_sufficiency']
    if state not in ('SUFFICIENT','CONTEXT_REQUIRED'):
        return errors+['invalid context-sufficiency state']
    if row['final_label'] not in LABELS:errors.append('invalid final label')
    if row['workflow_state'] not in ('RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW'):
        errors.append('invalid workflow state')
    if state=='CONTEXT_REQUIRED':
        if row['context_reason_code'] not in REASONS:errors.append('missing/invalid context reason')
        for k,expected in {'facet_judgments':[], 'theme_level_challenge':None,
                           'theme_level_challenge_target':None,'theme_level_challenge_evidence_span':None,
                           'theme_relevance':None}.items():
            if row[k]!=expected:errors.append('context gate violates '+k)
        if row['final_label']!='CONTEXT_REQUIRED':errors.append('incorrect context-required label')
    else:
        if row['context_reason_code'] is not None:errors.append('context reason not null when sufficient')
        facets=row['facet_judgments']
        if not isinstance(facets,list) or len(facets)!=2:
            return errors+['must have exactly two facet judgments']
        if not all(isinstance(f,dict) and {'facet_id','relation','evidence_span'}<=f.keys() for f in facets):
            return errors+['malformed facet judgment']
        ids=[f['facet_id'] for f in facets]
        if set(ids)!=set(FACETS) or len(set(ids))!=2:
            errors.append('facet IDs must be F1/F2 once each')
        statuses=[]
        for f in facets:
            rel,span=f['relation'],f['evidence_span']
            if rel not in STATES:errors.append('INQUIRY facet relation must not be CHALLENGED')
            elif rel=='SUPPORTED':
                if not isinstance(span,str) or not span or span not in source:
                    errors.append('SUPPORTED requires exact authorized span')
            elif span is not None:errors.append('NOT_ESTABLISHED span must be null')
            statuses.append(rel)
        ch=row['theme_level_challenge']
        if ch not in ('PRESENT','ABSENT'):errors.append('invalid challenge flag')
        elif ch=='PRESENT':
            target,span=row['theme_level_challenge_target'],row['theme_level_challenge_evidence_span']
            if not isinstance(target,str) or not target.strip():errors.append('challenge must name necessary framing')
            if not isinstance(span,str) or not span or span not in source:
                errors.append('challenge requires literal span')
        elif row['theme_level_challenge_target'] is not None or row['theme_level_challenge_evidence_span'] is not None:
            errors.append('ABSENT challenge requires null target and span')
        if all(s in STATES for s in statuses) and ch in ('PRESENT','ABSENT'):
            has_support='SUPPORTED' in statuses
            if ch=='PRESENT' or has_support:
                if row['theme_relevance'] is not None:errors.append('relevance must be null with support or challenge')
            elif row['theme_relevance'] not in ('RELATED','UNRELATED'):
                errors.append('relevance required with zero support')
            try:
                expected=aggregate('INQUIRY','SUFFICIENT',tuple(statuses),ch,row['theme_relevance'])
                if row['final_label']!=expected:
                    errors.append('label not deterministically derived')
            except ValueError:
                errors.append('cannot aggregate incomplete record')
    if level in ('C0','C1','C2') and row['final_label'] in LABELS:
        if row['workflow_state']!=workflow(level,row['final_label']):
            errors.append('incorrect standard workflow transition')
    return errors


def compare_reports(own_path:Path,other_path:Path)->int:
    try:
        a,b=load_json(own_path),load_json(other_path)
    except (OSError,ValueError) as exc:
        print('CROSS-MACHINE RESULT: FAIL; cannot load report:',exc,file=sys.stderr)
        return 2
    keys=('validation_status','sha256','validator_sha256','check_counts','test_counts',
          'failed_checks','contract_definition','check_names')
    differences=[k for k in keys if k not in a or k not in b or a[k]!=b[k]]
    passed=a.get('validation_status')==b.get('validation_status')=='PASS' and not differences
    print('This report:',own_path)
    print('Other report:',other_path)
    for k in keys:print(('DIFF' if k in differences else 'MATCH')+': '+k)
    print('CROSS-MACHINE RESULT:','PASS' if passed else 'FAIL')
    return 0 if passed else 1


def main()->int:
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--tag',choices=('local','sol'),default='local',help='Report filename suffix; does NOT independently authenticate a machine')
    ap.add_argument('--compare',type=Path,help='Compare the existing reports; does not revalidate')
    opts=ap.parse_args()
    own=OUT/('results_'+opts.tag+'.json')
    if opts.compare:
        if not own.is_file():
            print('Missing local report: '+str(own),file=sys.stderr);return 2
        return compare_reports(own,opts.compare)
    checks=[]
    counts={'global_aggregation':0,'global_one_of':0,'workflow':0,
            'inquiry_aggregation':0,'inquiry_context':0,'record_positive':0,'record_rejections':0}
    def check(name:str,condition:bool,detail:str=''):
        checks.append({'name':name,'status':'PASS' if bool(condition) else 'FAIL','detail':str(detail)})

    loaded={}; hashes={}
    for key,path in FILES.items():
        check('required file '+key,path.is_file(),str(path) if not path.is_file() else '')
        if not path.is_file():continue
        try:
            hashes[key]=sha(path)
            if key in PINS:
                check('exact pinned SHA '+key,hashes[key]==PINS[key],hashes[key])
            elif key.startswith('canonical_'):
                stem=key.split('_')[1]
                check('canonical source SHA '+key,hashes[key]==PINS[stem],hashes[key])
            if path.suffix=='.json':loaded[key]=load_json(path)
            elif path.suffix=='.jsonl':loaded[key]=load_jsonl(path)
            elif path.suffix=='.md':loaded[key]=path.read_text(encoding='utf-8')
        except (OSError,UnicodeError,ValueError) as exc:
            check('read and parse '+key,False,str(exc))

    for key,path in (('policy',POLICY),('rhetoric',RHETORIC),('wisdom',WISDOM),
                     ('epistemic',EPISTEMIC),('justice_piety',CONTRACT)):
        check('SHA-256 manifest '+key,key in hashes and manifest_valid(path.with_suffix('.sha256'),path.name,hashes.get(key,'')))
    for name in ('v04','v05'):
        check('canonical candidate matches source_basis '+name,
              hashes.get(name) is not None and hashes.get('canonical_'+name)==hashes.get(name))

    pol=loaded.get('policy',{});c=loaded.get('justice_piety',{})
    prior=[loaded.get(k,{}) for k in ('rhetoric','wisdom','epistemic')]
    check('frozen policy schema/id/version',pol.get('schema_name')=='P1A_Evidence_v0.5.3_GlobalSemanticVerificationPolicy'
          and pol.get('schema_version')=='v0.3' and pol.get('policy_id')=='P1A_v0.5.3_global_semantic_verification')
    check('six-label vocabulary unchanged',pol.get('semantic_labels')==list(LABELS))
    check('frozen INQUIRY facet status choices',pol.get('theme_types',{}).get('INQUIRY',{}).get('facet_relations')==list(STATES)
          and pol.get('theme_types',{}).get('INQUIRY',{}).get('challenge_mode')=='THEME_LEVEL_ONLY')
    check('frozen PROPOSITION facet status choices',pol.get('theme_types',{}).get('PROPOSITION',{}).get('facet_relations')==['SUPPORTED','CHALLENGED','NOT_ESTABLISHED'])
    check('INQUIRY facet-level CHALLENGED forbidden',pol.get('challenge_policy',{}).get('INQUIRY',{}).get('facet_level_CHALLENGED_allowed') is False
          and pol.get('challenge_policy',{}).get('INQUIRY',{}).get('final_CHALLENGES_condition')=='theme_level_challenge == PRESENT')
    check('INQUIRY theme-level guardrails',len(pol.get('challenge_policy',{}).get('INQUIRY',{}).get('guardrails',[]))==3
          and pol.get('theme_types',{}).get('INQUIRY',{}).get('theme_level_challenge_target_required') is True)
    check('context levels and six reason codes',pol.get('context_policy',{}).get('levels')==['C0','C1','C2']
          and pol.get('context_policy',{}).get('reason_codes')==list(REASONS))
    gates=pol.get('context_policy',{}).get('record_invariants',{}).get('when_CONTEXT_REQUIRED',{})
    check('frozen context gate invariants',gates.get('facet_judgments')=='EMPTY_LIST'
          and gates.get('context_reason_code')=='EXACTLY_ONE_VALID_REASON_CODE'
          and gates.get('final_label')=='CONTEXT_REQUIRED')
    ev=pol.get('evidence_policy',{})
    check('authorized exact textual evidence required',ev.get('authorized_context_only') is True
          and all(ev.get(k,{}).get('evidence_span')=='REQUIRED_EXACT_LITERAL_SUBSTRING' for k in ('SUPPORTED','CHALLENGED'))
          and ev.get('NOT_ESTABLISHED',{}).get('evidence_span','MISSING') is None)
    check('frozen INQUIRY theme-level evidence requirements',ev.get('theme_level_challenge_PRESENT',{}).get('theme_level_challenge_evidence_span')=='REQUIRED_EXACT_LITERAL_SUBSTRING'
          and ev.get('theme_level_challenge_PRESENT',{}).get('theme_level_challenge_target')=='REQUIRED_SHORT_DESCRIPTION_OF_CHALLENGED_FRAMING_OR_PRESUPPOSITION')
    check('frozen relevance evaluation rules',pol.get('relevance_policy',{}).get('values')==['RELATED','UNRELATED']
          and pol.get('relevance_policy',{}).get('otherwise')=='theme_relevance MUST be null')
    check('six-label deterministic precedence',pol.get('deterministic_aggregation',{}).get('precedence')==['CONTEXT_REQUIRED','CHALLENGES','DIRECT_SUPPORT','QUALIFIED_SUPPORT','RELATED_ONLY','NO_SUPPORT'])
    check('label computed only by deterministic code',pol.get('deterministic_aggregation',{}).get('final_label_source')=='DETERMINISTIC_CODE_ONLY'
          and pol.get('deterministic_aggregation',{}).get('llm_may_not_override_final_label') is True)
    check('fixed workflow states',pol.get('workflow_policy',{}).get('states')==['RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW'])
    check('one_of group semantics unchanged',pol.get('facet_and_obligation_policy',{}).get('facet_roles')==['REQUIRED','ONE_OF','NONDECISIVE'])
    check('schema output record always-present fields',pol.get('output_record_policy',{}).get('always_present_fields')==list(OUTPUT_FIELDS))
    check('approval outside immutable JSON',pol.get('freeze_and_versioning_policy',{}).get('approval_state_is_external_to_hashed_json') is True
          and all(not has_status_fields(x) for x in [pol,c]+prior))
    check('prior frozen contracts remain pinned to policy',all(x.get('global_policy_reference',{}).get('policy_sha256')==PINS['policy'] for x in prior))
    check('new contract schema/theme/version/type',c.get('schema_name')=='P1A_Evidence_v0.5.3_ThemeFacetContract'
          and c.get('schema_version')=='v0.3' and c.get('theme_id')==THEME_ID
          and c.get('theme_label')==THEME_LABEL and c.get('theme_type')=='INQUIRY')
    ref=c.get('global_policy_reference',{})
    check('new contract exact frozen policy reference',ref.get('policy_id')==pol.get('policy_id')
          and ref.get('policy_sha256')==PINS['policy'] and ref.get('policy_file')==POLICY.name and ref.get('policy_version')=='v0.3')
    check('original definition byte-for-byte',c.get('frozen_definition')==DEFINITION)
    src=c.get('source_candidate_reference',{})
    check('source ID/work and historical provenance',src.get('candidate_id')==CANDIDATE_ID
          and src.get('source_id')==SOURCE_ID and src.get('work')=='Euthyphro'
          and src.get('candidate_record_review_status')=='UNREVIEWED'
          and src.get('candidate_record_structural_validation')=='STRUCTURALLY_VALID')
    check('candidate source filenames and SHAs',src.get('candidate_file_sha256')==PINS['v04']
          and src.get('refined_candidate_file_sha256')==PINS['v05']
          and Path(src.get('candidate_file','')).name==V04.name
          and Path(src.get('refined_candidate_file','')).name==V05.name)
    for source in ('v04','v05'):
        rows=loaded.get(source,[])
        matches=[r for r in rows if isinstance(r,dict) and r.get('candidate_id')==CANDIDATE_ID] if isinstance(rows,list) else []
        check('exactly one theme candidate '+source,len(matches)==1)
        if len(matches)==1:
            row=matches[0]
            check('exact candidate identity and definition '+source,
                  row.get('candidate_definition')==DEFINITION and row.get('candidate_theme_label')==THEME_LABEL
                  and row.get('work')=='Euthyphro' and row.get('source_id')==SOURCE_ID)
            check('source historical review status '+source,row.get('review_status')=='UNREVIEWED'
                  and row.get('structural_validation')=='STRUCTURALLY_VALID')
    check('exactly two REQUIRED facets in order',[(f.get('facet_id'),f.get('facet_role')) for f in c.get('facets',[]) if isinstance(f,dict)]
          == [('F1','REQUIRED'),('F2','REQUIRED')])
    fm={f.get('facet_id'):f for f in c.get('facets',[]) if isinstance(f,dict)}
    for fid,expected in FACETS.items():
        check('approved facet wording/scope '+fid,all(fm.get(fid,{}).get(k)==v for k,v in expected.items()))
    check('no ONE_OF or nondecisive facets',c.get('alternative_groups')==[] and c.get('nondecisive_facets')==[])
    check('exact F1 F2 decisive obligation order',c.get('decisive_obligations')==[
        {'obligation_id':'O1','type':'FACET','reference':'F1'},
        {'obligation_id':'O2','type':'FACET','reference':'F2'}])
    check('strict F1 AND F2 formula',c.get('direct_support_formula')=='F1 AND F2')
    scopes=c.get('scope_notes',[]);exclusions=c.get('exclusion_notes',[])
    check('eight exclusion notes preserved',isinstance(exclusions,list) and len(exclusions)==8)
    check('direction F2 just-action to piety',any('just action' in s and 'piety' in s for s in scopes if isinstance(s,str))
          and any('converse implication' in s for s in exclusions if isinstance(s,str)))
    check('INQUIRY answers not misread as ONE_OF',any('ONE_OF' in s for s in scopes if isinstance(s,str))
          and any('disagreement with one answer' in s.lower() for s in scopes if isinstance(s,str)))
    prov=c.get('provenance',{})
    check('development-set informed provenance',prov.get('development_exposure')=='DEVELOPMENT_SET_INFORMED'
          and prov.get('eligible_as_held_out_validation_evidence') is False
          and prov.get('prior_project_exposure_to_theme_passages_or_judgments') is True)
    review=c.get('review_basis',{})
    check('source of human approval and no revisions',review.get('worksheet')==WORKSHEET.name
          and review.get('worksheet_decision')=='ACCEPT_DRAFT_AS_WRITTEN'
          and review.get('worksheet_review_date_as_recorded')=='2026-11-21'
          and review.get('implemented_revisions')==[])
    ws=loaded.get('worksheet','')
    check('worksheet exact theme definition and candidate ID',DEFINITION in ws and CANDIDATE_ID in ws)
    check('worksheet explicit owner acceptance record', '**Human-owner decision:** `ACCEPT_DRAFT_AS_WRITTEN`' in ws
          and '**Review date (owner confirmation):** `2026-11-21`' in ws
          and 'I approve the Justice and Piety calibration as written' in ws)
    check('worksheet original definition verified','**Definition exact:** `[x] YES / [ ] NO`' in ws)
    check('worksheet both facets accepted',ws.count('**Decision:** `ACCEPT`')==2)
    check('worksheet formula, alternatives and INQUIRY challenge accepted',all(phrase in ws for phrase in
          ('**Formula decision:** `ACCEPT`','**No-ONE_OF decision:** `ACCEPT`',
           '**Decision on challenge and support boundaries:** `ACCEPT`')))
    exclusions_section=ws.split('## E. Guard against overclaiming',1)[-1].split('## F.',1)[0]
    policy_section=ws.split('## F. Frozen-policy compatibility review',1)[-1].split('## G.',1)[0]
    check('worksheet eight exclusions reviewed',len(re.findall(r'^- \[x\] ',exclusions_section,re.M))==8)
    check('worksheet eleven policy checks reviewed',len(re.findall(r'^- \[x\] ',policy_section,re.M))==11)
    check('worksheet hypothetical rows accepted','**Hypothetical-table decision:** `[x] YES / [ ] NEEDS CORRECTION`' in ws)
    check('worksheet does not authorize freeze','does not freeze' in ws.lower() or 'does not freeze the contract' in ws.lower())

    regression_errors=[]
    # Same 198 global states as predecessor validators, from pinned policy.
    for theme_type in ('INQUIRY','PROPOSITION'):
        counts['global_aggregation']+=1
        if aggregate(theme_type,'CONTEXT_REQUIRED',(),None,None)!='CONTEXT_REQUIRED':regression_errors.append(('context',theme_type))
    for states in itertools.product(STATES,repeat=4):
        counts['global_aggregation']+=1
        if aggregate('INQUIRY','SUFFICIENT',states,'PRESENT',None)!='CHALLENGES':regression_errors.append(('INQUIRY challenge',states))
        for rel in (('RELATED','UNRELATED') if 'SUPPORTED' not in states else (None,)):
            counts['global_aggregation']+=1
            expected=('DIRECT_SUPPORT' if states.count('SUPPORTED')==4 else
                      'QUALIFIED_SUPPORT' if 'SUPPORTED' in states else
                      'RELATED_ONLY' if rel=='RELATED' else 'NO_SUPPORT')
            if aggregate('INQUIRY','SUFFICIENT',states,'ABSENT',rel)!=expected:regression_errors.append(('INQUIRY',states,rel))
    for states in itertools.product(('SUPPORTED','CHALLENGED','NOT_ESTABLISHED'),repeat=4):
        counts['global_aggregation']+=1
        if aggregate('PROPOSITION','SUFFICIENT',states,'PRESENT',None)!='CHALLENGES':regression_errors.append(('PROPOSITION challenge',states))
        for rel in (('RELATED','UNRELATED') if all(s=='NOT_ESTABLISHED' for s in states) else (None,)):
            counts['global_aggregation']+=1
            expected=('CHALLENGES' if 'CHALLENGED' in states else
                      'DIRECT_SUPPORT' if states.count('SUPPORTED')==4 else
                      'QUALIFIED_SUPPORT' if 'SUPPORTED' in states else
                      'RELATED_ONLY' if rel=='RELATED' else 'NO_SUPPORT')
            if aggregate('PROPOSITION','SUFFICIENT',states,'ABSENT',rel)!=expected:regression_errors.append(('PROPOSITION',states,rel))
    check('global aggregation regression',not regression_errors,f"{counts['global_aggregation']} cases, {len(regression_errors)} failures")
    onecases=[('INQUIRY',['SUPPORTED','NOT_ESTABLISHED'],'SUPPORTED'),
              ('INQUIRY',['NOT_ESTABLISHED','NOT_ESTABLISHED'],'NOT_ESTABLISHED'),
              ('PROPOSITION',['SUPPORTED','CHALLENGED'],'SUPPORTED'),
              ('PROPOSITION',['CHALLENGED','CHALLENGED'],'CHALLENGED'),
              ('PROPOSITION',['CHALLENGED','NOT_ESTABLISHED'],'NOT_ESTABLISHED'),
              ('PROPOSITION',['NOT_ESTABLISHED','NOT_ESTABLISHED'],'NOT_ESTABLISHED')]
    mismatches=[]
    for typ,states,exp in onecases:
        counts['global_one_of']+=1
        if one_of(typ,states)!=exp:mismatches.append((typ,states,exp))
    check('frozen ONE_OF regression (candidate does not use ONE_OF)',not mismatches,f"{counts['global_one_of']} cases")
    workflowcases=[('C0','CONTEXT_REQUIRED',False,'CONTEXT_ESCALATION_REQUIRED'),
                   ('C1','CONTEXT_REQUIRED',False,'CONTEXT_ESCALATION_REQUIRED'),
                   ('C2','CONTEXT_REQUIRED',False,'HUMAN_REVIEW'),
                   ('C0','DIRECT_SUPPORT',False,'RESOLVED'),('C1','QUALIFIED_SUPPORT',False,'RESOLVED'),
                   ('C2','NO_SUPPORT',False,'RESOLVED'),('C1','DIRECT_SUPPORT',True,'HUMAN_REVIEW')]
    workflow_bad=[]
    for level,label,unresolved,expected in workflowcases:
        counts['workflow']+=1
        if workflow(level,label,unresolved)!=expected:workflow_bad.append((level,label))
    check('frozen context/workflow transitions regression',not workflow_bad,f"{counts['workflow']} cases")

    failures=[];record_positives=[]
    for states in itertools.product(STATES,repeat=2):
        for ch in ('ABSENT','PRESENT'):
            relevances=('RELATED','UNRELATED') if ch=='ABSENT' and all(v=='NOT_ESTABLISHED' for v in states) else (None,)
            for relevance in relevances:
                counts['inquiry_aggregation']+=1
                expected=('CHALLENGES' if ch=='PRESENT' else
                          'DIRECT_SUPPORT' if all(v=='SUPPORTED' for v in states) else
                          'QUALIFIED_SUPPORT' if 'SUPPORTED' in states else
                          'RELATED_ONLY' if relevance=='RELATED' else 'NO_SUPPORT')
                got=aggregate('INQUIRY','SUFFICIENT',states,ch,relevance)
                if expected!=got:failures.append((states,ch,relevance,expected,got))
                record=make_row(states,challenge=ch,relevance=relevance)
                counts['record_positive']+=1
                errs=validate_record(record,sample_context())
                if errs:record_positives.append((states,ch,relevance,errs))
    check('exhaustive two-facet INQUIRY aggregation with challenge precedence',not failures,
          f"{counts['inquiry_aggregation']} cases, {len(failures)} failures")
    ctx_fail=[]
    for level,reason in itertools.product(('C0','C1','C2'),REASONS):
        counts['inquiry_context']+=1
        rec=make_row(level=level,reason=reason)
        if rec['workflow_state']!=workflow(level,'CONTEXT_REQUIRED'):ctx_fail.append((level,reason))
        counts['record_positive']+=1
        probs=validate_record(rec,sample_context())
        if probs:record_positives.append((level,reason,probs))
    check('all six context reasons at C0 C1 C2',not ctx_fail,f"{counts['inquiry_context']} cases")
    check('all valid synthetic output records admitted',not record_positives,
          f"{counts['record_positive']} cases, {len(record_positives)} failures")

    invalid=[]
    valid=make_row(('SUPPORTED','SUPPORTED'))
    def mutate(name,prototype,edit):
        row=copy.deepcopy(prototype);edit(row);invalid.append((name,row))
    mutate('missing item field',valid,lambda r:r.pop('context_reason_code'))
    mutate('blank item id',valid,lambda r:r.__setitem__('item_id',''))
    mutate('wrong theme id',valid,lambda r:r.__setitem__('theme_id','other'))
    mutate('wrong policy hash',valid,lambda r:r.__setitem__('global_policy_sha256','0'*64))
    mutate('wrong contract hash',valid,lambda r:r.__setitem__('theme_contract_sha256','0'*64))
    mutate('invalid context level',valid,lambda r:r.__setitem__('context_level','C3'))
    mutate('invalid context sufficiency',valid,lambda r:r.__setitem__('context_sufficiency','UNKNOWN'))
    mutate('wrong semantic label',valid,lambda r:r.__setitem__('final_label','OTHER'))
    mutate('wrong computed DIRECT label',valid,lambda r:r.__setitem__('final_label','QUALIFIED_SUPPORT'))
    mutate('wrong output workflow',valid,lambda r:r.__setitem__('workflow_state','HUMAN_REVIEW'))
    mutate('relevance present with support',valid,lambda r:r.__setitem__('theme_relevance','RELATED'))
    mutate('context reason while sufficient',valid,lambda r:r.__setitem__('context_reason_code','ANAPHORA_DEIXIS'))
    mutate('missing one facet',valid,lambda r:r['facet_judgments'].pop())
    mutate('duplicate facet ID',valid,lambda r:r['facet_judgments'][1].__setitem__('facet_id','F1'))
    mutate('unknown facet ID',valid,lambda r:r['facet_judgments'][1].__setitem__('facet_id','F3'))
    mutate('unsupported INQUIRY CHALLENGED relation',valid,lambda r:r['facet_judgments'][0].__setitem__('relation','CHALLENGED'))
    mutate('invalid facet relation',valid,lambda r:r['facet_judgments'][0].__setitem__('relation','POSSIBLE'))
    mutate('missing supported span',valid,lambda r:r['facet_judgments'][0].__setitem__('evidence_span',None))
    mutate('fabricated supported span',valid,lambda r:r['facet_judgments'][0].__setitem__('evidence_span','invented passage'))
    mutate('facet without evidence_span field',valid,lambda r:r['facet_judgments'][0].pop('evidence_span'))
    mutate('invalid theme challenge flag',valid,lambda r:r.__setitem__('theme_level_challenge','UNKNOWN'))
    mutate('ABSENT theme challenge has target',valid,lambda r:r.__setitem__('theme_level_challenge_target','target'))
    mutate('ABSENT theme challenge has span',valid,lambda r:r.__setitem__('theme_level_challenge_evidence_span','synthetic inquiry framing challenge span'))
    noest=make_row(('NOT_ESTABLISHED','SUPPORTED'))
    mutate('NOT_ESTABLISHED has span',noest,lambda r:r['facet_judgments'][0].__setitem__('evidence_span','synthetic F1 supported span'))
    zero=make_row(('NOT_ESTABLISHED','NOT_ESTABLISHED'),relevance='RELATED')
    mutate('no relevance at zero support',zero,lambda r:r.__setitem__('theme_relevance',None))
    mutate('invalid relevance at zero support',zero,lambda r:r.__setitem__('theme_relevance','UNKNOWN'))
    challenged=make_row(('SUPPORTED','SUPPORTED'),challenge='PRESENT')
    mutate('missing challenge target',challenged,lambda r:r.__setitem__('theme_level_challenge_target',None))
    mutate('missing challenge span',challenged,lambda r:r.__setitem__('theme_level_challenge_evidence_span',None))
    mutate('fabricated challenge span',challenged,lambda r:r.__setitem__('theme_level_challenge_evidence_span','fabricated quote'))
    mutate('incorrect challenge precedence',challenged,lambda r:r.__setitem__('final_label','DIRECT_SUPPORT'))
    mutate('relevance supplied despite challenge',challenged,lambda r:r.__setitem__('theme_relevance','RELATED'))
    gated=make_row(reason='ELLIPTICAL_REPLY')
    mutate('missing context reason at gate',gated,lambda r:r.__setitem__('context_reason_code',None))
    mutate('invalid context reason at gate',gated,lambda r:r.__setitem__('context_reason_code','OTHER'))
    mutate('nonempty facet judgments despite gate',gated,lambda r:r.__setitem__('facet_judgments',[{'facet_id':'F1'}]))
    mutate('non-null challenge despite gate',gated,lambda r:r.__setitem__('theme_level_challenge','ABSENT'))
    mutate('challenge target despite gate',gated,lambda r:r.__setitem__('theme_level_challenge_target','framing'))
    mutate('challenge span despite gate',gated,lambda r:r.__setitem__('theme_level_challenge_evidence_span','synthetic inquiry framing challenge span'))
    mutate('relevance despite context gate',gated,lambda r:r.__setitem__('theme_relevance','RELATED'))
    mutate('incorrect context gate label',gated,lambda r:r.__setitem__('final_label','NO_SUPPORT'))
    mutate('incorrect C0 context workflow',gated,lambda r:r.__setitem__('workflow_state','RESOLVED'))
    c2=make_row(level='C2',reason='ARGUMENT_DEPENDENCY')
    mutate('incorrect C2 context workflow',c2,lambda r:r.__setitem__('workflow_state','CONTEXT_ESCALATION_REQUIRED'))
    rejected=[]
    for label,rec in invalid:
        counts['record_rejections']+=1
        if not validate_record(rec,sample_context()):rejected.append(label)
    check('reject malformed/fabricated/incorrect output records',not rejected,
          f"{counts['record_rejections']} negative cases, missed={rejected}")

    failed=[x for x in checks if x['status']=='FAIL']
    result={'validation_status':'FAIL' if failed else 'PASS',
            'contract_definition':DEFINITION,'sha256':hashes,
            'validator_sha256':sha(Path(__file__)),
            'check_counts':{'passed':len(checks)-len(failed),'failed':len(failed),'total':len(checks)},
            'test_counts':counts,'check_names':[r['name'] for r in checks],
            'failed_checks':[r['name'] for r in failed],'checks':checks,
            'scope':'Structural integrity + synthetic deterministic INQUIRY, context, evidence and workflow tests only; no passage-level semantic accuracy, held-out experiment, or freeze authorization.'}
    OUT.mkdir(parents=True,exist_ok=True)
    own.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    report=OUT/('report_'+opts.tag+'.md')
    lines=['# P1A Evidence v0.5.3 — Justice and Piety Step 3 v0.3','',
           '**Result:** '+result['validation_status'],
           '**Scope:** Exact-byte integrity, frozen policy regression, definition-side validation, synthetic INQUIRY evidence/context tests; no passage-level inference or freeze.','',
           '## Exact SHA-256 fingerprints','']
    lines.extend('- '+k+': `'+v+'`' for k,v in sorted(hashes.items()))
    lines+=['','**Validator SHA-256:** `'+result['validator_sha256']+'`','','## Structural and reference checks','']
    lines.extend('- '+c['status']+' — '+c['name']+((' ('+c['detail']+')') if c['detail'] else '') for c in checks)
    lines+=['','## Deterministic and synthetic tests','']
    lines.extend('- '+k+': '+str(v) for k,v in counts.items())
    lines+=['','## Interpretation','',
            'A PASS permits proceeding to separate freeze-signoff; it does not freeze the theme.' if not failed else
            'FAIL: do not freeze. Resolve required file/integrity or deterministic failures and rerun on both environments.',
            'Literal substring verification proves that a quoted span exists in the supplied authorized context. It cannot establish philosophical support or correct source attribution by itself.','']
    report.write_text('\n'.join(lines),encoding='utf-8')
    print('Validation:',result['validation_status'])
    print('Structural checks: {}/{} passed'.format(len(checks)-len(failed),len(checks)))
    for name,n in counts.items():print(name+':',n)
    if failed:
        print('Failed checks:')
        for c in failed:print(' -',c['name'],c['detail'])
    print('JSON report:',own)
    print('Markdown report:',report)
    return 1 if failed else 0


if __name__=='__main__':
    try:sys.exit(main())
    except Exception as exc:
        print('VALIDATION ABORTED:',type(exc).__name__,exc,file=sys.stderr)
        sys.exit(2)
