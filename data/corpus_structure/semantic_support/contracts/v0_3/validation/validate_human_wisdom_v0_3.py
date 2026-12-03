#!/usr/bin/env python3
"""Read-only validation of P1A v0.5.3 human-wisdom v0.3 freeze candidate.

No third-party packages, network, git, or SOL-specific dependencies.
Writes ONLY results_<tag>.json and report_<tag>.md into validation/human_wisdom_v0_3/.
Frozen global policy, rhetoric contract, wisdom contract and signoffs are never edited.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import itertools
import json
import platform
import re
import socket
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # .../contracts/v0_3
VAL = ROOT / 'validation' / 'human_wisdom_v0_3'
POLICY = ROOT / 'policy' / 'p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
RHETORIC = ROOT / 'themes' / 'rhetoric_vs_other_arts_in_function_and_scope' / 'p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json'
WISDOM_DIR = ROOT / 'themes' / 'the_nature_of_human_wisdom'
WISDOM = WISDOM_DIR / 'p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json'
WORKSHEET = WISDOM_DIR / 'the_nature_of_human_wisdom_manual_facet_calibration_v0_1_reviewed.md'
ORIGINAL = VAL / 'source_basis' / 'p1a_theme_candidates_v0.4_smoke.jsonl'
REFINED = VAL / 'source_basis' / 'p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl'
PINS = {
    'policy': 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d',
    'rhetoric': '16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674',
    'wisdom': '8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8',
    'v04': '45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1',
    'v05': 'c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a',
    'worksheet': '75c118274f2a266ab9c892a17efd24b3eec7ad7c526b5f6bb37d59d0e099996e',
}
CANDIDATE_ID = 'plato_apology_jowett_gutenberg_1656__theme_batch_001__theme_cand_v04_01'
DEFINITION = 'A philosophical inquiry into whether human beings can possess true wisdom, and what it means to know that one knows nothing'
F1 = 'The inquiry asks whether human beings can possess true wisdom.'
F2 = 'The inquiry asks what it means to know that one knows nothing.'
ALLOWED_REASON_CODES = ('ANAPHORA_DEIXIS', 'ELLIPTICAL_REPLY', 'ARGUMENT_DEPENDENCY',
                        'SPEAKER_QUOTATION_AMBIGUITY', 'CHUNK_BOUNDARY_TRUNCATION',
                        'LOCAL_DISCOURSE_DEPENDENCY')
LABELS = ['DIRECT_SUPPORT', 'QUALIFIED_SUPPORT', 'CONTEXT_REQUIRED', 'CHALLENGES', 'RELATED_ONLY', 'NO_SUPPORT']


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding='utf-8'))


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def sha_manifest(path: Path):
    return path.read_text(encoding='utf-8').strip().split()[0]


def has_mutable_status_keys(obj):
    forbidden = {'contract_state', 'freeze_status', 'approval_status', 'human_signoff_status'}
    if isinstance(obj, dict):
        return any(k in forbidden or has_mutable_status_keys(v) for k, v in obj.items())
    if isinstance(obj, list):
        return any(has_mutable_status_keys(v) for v in obj)
    return False


def aggregate(theme_type, context_sufficiency, obligations, challenge, relevance):
    """Independent deterministic interpretation of the frozen policy (not an LLM decision)."""
    if context_sufficiency == 'CONTEXT_REQUIRED':
        return 'CONTEXT_REQUIRED'
    if theme_type == 'INQUIRY':
        challenged = challenge == 'PRESENT'
    elif theme_type == 'PROPOSITION':
        challenged = challenge == 'PRESENT' or 'CHALLENGED' in obligations
    else:
        raise ValueError('Invalid theme type')
    if challenged:
        return 'CHALLENGES'
    supported = sum(x == 'SUPPORTED' for x in obligations)
    if supported == len(obligations) and obligations:
        return 'DIRECT_SUPPORT'
    if supported:
        return 'QUALIFIED_SUPPORT'
    if relevance == 'RELATED':
        return 'RELATED_ONLY'
    if relevance == 'UNRELATED':
        return 'NO_SUPPORT'
    raise ValueError('Missing relevance when no decisive facet is supported')


def group_status(theme_type, statuses):
    if 'SUPPORTED' in statuses:
        return 'SUPPORTED'
    if theme_type == 'PROPOSITION' and all(s == 'CHALLENGED' for s in statuses):
        return 'CHALLENGED'
    return 'NOT_ESTABLISHED'


def workflow(level, final_label, unresolved=False):
    if unresolved:
        return 'HUMAN_REVIEW'
    if final_label == 'CONTEXT_REQUIRED':
        return 'HUMAN_REVIEW' if level == 'C2' else 'CONTEXT_ESCALATION_REQUIRED'
    return 'RESOLVED'


def validate_record(row, policy_sha, contract_sha, context):
    """Validate a synthetic record against frozen policy field/logic invariants.
    The context string is synthetic and supplies the literal-span source.
    """
    errors = []
    required = {'item_id','theme_id','theme_contract_sha256','global_policy_sha256',
                'context_level','context_sufficiency','context_reason_code',
                'facet_judgments','theme_level_challenge','theme_level_challenge_target',
                'theme_level_challenge_evidence_span','theme_relevance','final_label',
                'workflow_state'}
    if not isinstance(row, dict) or not required.issubset(row):
        return ['missing required output fields']
    if row['theme_id'] != 'the_nature_of_human_wisdom': errors.append('incorrect theme ID')
    if row['theme_contract_sha256'] != contract_sha: errors.append('incorrect contract hash')
    if row['global_policy_sha256'] != policy_sha: errors.append('incorrect policy hash')
    if row['context_level'] not in ['C0','C1','C2']: errors.append('invalid context level')
    if row['context_sufficiency'] not in ['CONTEXT_REQUIRED','SUFFICIENT']:
        return errors + ['invalid context sufficiency']
    if row['final_label'] not in LABELS: errors.append('invalid final label')
    if row['workflow_state'] not in ['RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW']:
        errors.append('invalid workflow state')
    if row['context_sufficiency'] == 'CONTEXT_REQUIRED':
        if row['context_reason_code'] not in ALLOWED_REASON_CODES: errors.append('invalid context reason')
        for key, expected in [('facet_judgments',[]),('theme_level_challenge',None),
                              ('theme_level_challenge_target',None),
                              ('theme_level_challenge_evidence_span',None),('theme_relevance',None)]:
            if row[key] != expected: errors.append('invalid gated field '+key)
        if row['final_label'] != 'CONTEXT_REQUIRED': errors.append('invalid gated final label')
    else:
        if row['context_reason_code'] is not None: errors.append('context reason must be null')
        facets = row['facet_judgments']
        if not isinstance(facets, list) or len(facets) != 2:
            return errors + ['wrong number of facet judgments']
        ids = [f.get('facet_id') for f in facets if isinstance(f,dict)]
        if len(ids) != 2 or set(ids) != {'F1','F2'}: errors.append('missing/duplicate/unknown facet ID')
        if row['theme_level_challenge'] not in ['PRESENT','ABSENT']:
            errors.append('invalid theme challenge flag')
        if row['theme_level_challenge'] == 'PRESENT':
            if not isinstance(row['theme_level_challenge_target'], str) or not row['theme_level_challenge_target'].strip():
                errors.append('theme challenge must identify challenged framing')
            span = row['theme_level_challenge_evidence_span']
            if not isinstance(span,str) or not span or span not in context:
                errors.append('theme challenge missing literal evidence')
        elif row['theme_level_challenge_target'] is not None or row['theme_level_challenge_evidence_span'] is not None:
            errors.append('ABSENT theme challenge must have null target/span')
        statuses = []
        for f in facets:
            if not isinstance(f,dict):
                errors.append('malformed facet judgment')
                continue
            rel = f.get('relation')
            span = f.get('evidence_span')
            if rel not in ['SUPPORTED','NOT_ESTABLISHED']:
                errors.append('illegal INQUIRY facet relation')
            if rel == 'SUPPORTED' and (not isinstance(span,str) or not span or span not in context):
                errors.append('SUPPORTED requires literal evidence span')
            if rel == 'NOT_ESTABLISHED' and span is not None:
                errors.append('NOT_ESTABLISHED must have null span')
            statuses.append(rel)
        challenge = row['theme_level_challenge']
        if challenge in ['PRESENT','ABSENT'] and len(statuses)==2 and all(s in ('SUPPORTED','NOT_ESTABLISHED') for s in statuses):
            if challenge == 'PRESENT' or any(s == 'SUPPORTED' for s in statuses):
                if row['theme_relevance'] is not None: errors.append('theme relevance must be null')
            elif row['theme_relevance'] not in ['RELATED','UNRELATED']:
                errors.append('theme relevance required only at zero support')
            try:
                expected = aggregate('INQUIRY','SUFFICIENT',statuses,challenge,row['theme_relevance'])
                if row['final_label'] != expected: errors.append('final label differs from deterministic aggregation')
            except ValueError:
                errors.append('cannot deterministically aggregate record')
    # An unresolved trigger is external to this schema. For normal cases, enforce transition.
    expected_workflow = workflow(row['context_level'],row['final_label'])
    if row['workflow_state'] != expected_workflow:
        errors.append('incorrect standard workflow transition')
    return errors


def make_row(statuses, level='C0', challenge='ABSENT', relevance=None, reason=None,
             contract_sha=PINS['wisdom'], policy_sha=PINS['policy']):
    ctx='synthetic F1 evidence; synthetic F2 evidence; explicit challenge text'
    if reason is not None:
        label = 'CONTEXT_REQUIRED'
        facets = []
        challenge = None
        relevance = None
    else:
        facets = [{'facet_id':f'F{i}', 'relation':s,
                   'evidence_span': f'synthetic F{i} evidence' if s=='SUPPORTED' else None}
                  for i,s in enumerate(statuses,1)]
        label = aggregate('INQUIRY','SUFFICIENT',list(statuses),challenge,relevance)
    return {
        'item_id':'synthetic_policy_unit_test',
        'theme_id':'the_nature_of_human_wisdom',
        'theme_contract_sha256':contract_sha,
        'global_policy_sha256':policy_sha,
        'context_level':level,
        'context_sufficiency':'CONTEXT_REQUIRED' if reason else 'SUFFICIENT',
        'context_reason_code':reason,
        'facet_judgments':facets,
        'theme_level_challenge':challenge,
        'theme_level_challenge_target':'synthetic framing' if challenge=='PRESENT' else None,
        'theme_level_challenge_evidence_span':'explicit challenge text' if challenge=='PRESENT' else None,
        'theme_relevance':relevance,
        'final_label':label,
        'workflow_state':workflow(level,label)
    },ctx


def compare_reports(local_path, remote_path):
    a,b = read_json(local_path),read_json(remote_path)
    keys = ('validation_status','sha256','check_counts','test_counts','failed_checks', 'contract_definition')
    mismatches = [k for k in keys if a.get(k) != b.get(k)]
    valid = a.get('validation_status') == b.get('validation_status') == 'PASS' and not mismatches
    print('Local report:',local_path)
    print('Other report:',remote_path)
    for k in keys:
        print(('MATCH' if k not in mismatches else 'DIFF')+': '+k)
    print('CROSS-MACHINE RESULT:', 'PASS' if valid else 'FAIL')
    return 0 if valid else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tag',choices=['local','sol'],default='local',help='Report filename suffix, not a machine assertion')
    parser.add_argument('--compare',type=Path,metavar='OTHER_REPORT',help='Compare with results_<tag>.json; do not run validation')
    args=parser.parse_args()
    own_report=VAL/('results_'+args.tag+'.json')
    if args.compare:
        if not own_report.exists():
            print('ERROR: Run validation first: '+str(own_report),file=sys.stderr)
            return 2
        return compare_reports(own_report,args.compare)

    checks=[]
    counts={'global_aggregation':0,'global_one_of':0,'workflow':0,
            'wisdom_aggregation':0,'wisdom_context':0,'record_positive':0,'record_rejections':0}
    def check(name, ok, detail=''):
        checks.append({'name':name,'status':'PASS' if ok else 'FAIL','detail':detail})

    artifacts={'policy':POLICY, 'rhetoric':RHETORIC, 'wisdom':WISDOM,
               'v04':ORIGINAL, 'v05':REFINED, 'worksheet':WORKSHEET}
    actual={}
    loaded={}
    for key,path in artifacts.items():
        if not path.is_file():
            check('required file '+key,False,str(path))
            continue
        actual[key]=digest(path)
        check('sha256 exact bytes '+key,actual[key] == PINS[key],actual[key])
        if path.suffix=='.json':
            try: loaded[key]=read_json(path)
            except Exception as e: check('valid JSON '+key,False,str(e))
    for key,path in [('policy',POLICY),('rhetoric',RHETORIC),('wisdom',WISDOM)]:
        spath=path.with_suffix('.sha256')
        check('adjacent checksum manifest '+key,
              spath.is_file() and key in actual and sha_manifest(spath)==actual[key])

    if 'policy' not in loaded or 'wisdom' not in loaded or 'rhetoric' not in loaded:
        print('ERROR: Cannot validate missing/invalid frozen policy or contract.',file=sys.stderr)
        return 2
    pol=loaded['policy']; w=loaded['wisdom']; rhetoric=loaded['rhetoric']
    check('frozen policy identity',pol.get('policy_id')=='P1A_v0.5.3_global_semantic_verification' and
          pol.get('schema_version')=='v0.3' and pol.get('schema_name')=='P1A_Evidence_v0.5.3_GlobalSemanticVerificationPolicy')
    check('frozen policy labels',pol.get('semantic_labels')==LABELS)
    check('frozen policy types and INQUIRY statuses',set(pol.get('theme_types',{}))=={'INQUIRY','PROPOSITION'} and
          pol['theme_types']['INQUIRY'].get('facet_relations')==['SUPPORTED','NOT_ESTABLISHED'])
    check('frozen policy no facet-level INQUIRY challenged',pol.get('challenge_policy',{}).get('INQUIRY',{}).get('facet_level_CHALLENGED_allowed') is False)
    check('frozen policy context reason codes',pol.get('context_policy',{}).get('reason_codes')==list(ALLOWED_REASON_CODES))
    check('frozen policy deterministic label precedence',pol.get('deterministic_aggregation',{}).get('precedence')==
          ['CONTEXT_REQUIRED','CHALLENGES','DIRECT_SUPPORT','QUALIFIED_SUPPORT','RELATED_ONLY','NO_SUPPORT'])
    check('LLM cannot override labels',pol.get('deterministic_aggregation',{}).get('final_label_source')=='DETERMINISTIC_CODE_ONLY'
          and pol.get('deterministic_aggregation',{}).get('llm_may_not_override_final_label') is True)
    check('frozen policy workflow',pol.get('workflow_policy',{}).get('states')==
          ['RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW'] and pol['workflow_policy'].get('human_review_is_semantic_label') is False)
    check('freeze is external to policy JSON',pol.get('freeze_and_versioning_policy',{}).get('approval_state_is_external_to_hashed_json') is True)
    check('contract contains no mutable freeze state',not has_mutable_status_keys(w))
    check('policy contains no mutable freeze state',not has_mutable_status_keys(pol))
    check('rhetoric remains intact and refers to frozen policy',rhetoric.get('global_policy_reference',{}).get('policy_sha256')==PINS['policy'])
    ref=w.get('global_policy_reference',{})
    check('wisdom uses exact frozen policy',ref.get('policy_sha256')==PINS['policy'] and
          ref.get('policy_version')=='v0.3' and ref.get('policy_id')==pol.get('policy_id') and
          ref.get('policy_file')==POLICY.name)
    check('contract schema and identity',w.get('schema_name')=='P1A_Evidence_v0.5.3_ThemeFacetContract' and
          w.get('schema_version')=='v0.3' and w.get('theme_id')=='the_nature_of_human_wisdom' and
          w.get('theme_type')=='INQUIRY' and w.get('theme_label')=='the nature of human wisdom')
    check('unaltered original definition',w.get('frozen_definition')==DEFINITION)
    source_ref=w.get('source_candidate_reference',{})
    check('source candidate metadata',source_ref.get('candidate_id')==CANDIDATE_ID and
          source_ref.get('source_id')=='plato_apology_jowett_gutenberg_1656' and
          source_ref.get('work')=='Apology' and source_ref.get('candidate_file_sha256')==PINS['v04'] and
          source_ref.get('candidate_record_review_status')=='UNREVIEWED' and
          source_ref.get('candidate_record_structural_validation')=='STRUCTURALLY_VALID')
    if 'v04' in actual and 'v05' in actual:
        try:
            original=read_jsonl(ORIGINAL); refined=read_jsonl(REFINED)
            ov=[o for o in original if o.get('candidate_id')==CANDIDATE_ID]
            rv=[r for r in refined if r.get('candidate_id')==CANDIDATE_ID]
            check('exactly one matching candidate in each source',len(ov)==len(rv)==1)
            if len(ov)==len(rv)==1:
                o,r=ov[0],rv[0]
                check('definition and label preserved v0.4 to v0.5 to contract',
                      o.get('candidate_definition')==r.get('candidate_definition')==w.get('frozen_definition') and
                      o.get('candidate_theme_label')==r.get('candidate_theme_label')==w.get('theme_label'))
                check('original candidate remains unreviewed structurally valid',o.get('review_status')=='UNREVIEWED' and
                      o.get('structural_validation')=='STRUCTURALLY_VALID')
        except Exception as e:
            check('source snapshots are valid JSONL',False,str(e))
    check('two and only two required facets',len(w.get('facets',[]))==2 and
          {f.get('facet_id') for f in w['facets']}=={'F1','F2'} and
          all(f.get('facet_role')=='REQUIRED' for f in w['facets']))
    facets={f.get('facet_id'):f for f in w.get('facets',[])}
    check('F1 exact accepted wording',facets.get('F1',{}).get('facet_text')==F1)
    check('F2 exact accepted wording',facets.get('F2',{}).get('facet_text')==F2)
    check('operational boundaries preserved',
          facets.get('F1',{}).get('review_note')=='Evidence must materially address the possibility or impossibility of human possession of true wisdom; it need not settle the question affirmatively. A bare mention of wisdom does not establish this facet.' and
          facets.get('F2',{}).get('review_note')=='Evidence must materially examine or interpret this reflective knowledge-of-ignorance question. Simply saying one does not know an isolated fact, or merely repeating the phrase without examining its meaning, is insufficient.')
    check('formula F1 AND F2; no alternatives/nondecisive',
          w.get('direct_support_formula')=='F1 AND F2' and
          w.get('alternative_groups')==[] and w.get('nondecisive_facets')==[])
    check('obligations exactly F1/F2',w.get('decisive_obligations')==[
        {'obligation_id':'O1','type':'FACET','reference':'F1'},
        {'obligation_id':'O2','type':'FACET','reference':'F2'}])
    prov=w.get('provenance',{})
    check('development provenance truthful',prov.get('development_exposure')=='DEVELOPMENT_SET_INFORMED' and
          prov.get('prior_project_exposure_to_theme_passages_or_judgments') is True and
          prov.get('eligible_as_held_out_validation_evidence') is False)
    rev=w.get('review_basis',{})
    check('review basis agrees with accepted worksheet',rev.get('worksheet')==WORKSHEET.name and
          rev.get('worksheet_decision')=='ACCEPT_DRAFT_AS_WRITTEN' and
          rev.get('worksheet_review_date_as_recorded')=='19-10-2026' and
          rev.get('implemented_revisions')==[])
    if WORKSHEET.is_file():
        worksheet=WORKSHEET.read_text(encoding='utf-8')
        check('human worksheet decision/date preserved byte-for-byte',
              '**Current decision:** `ACCEPT_DRAFT_AS_WRITTEN`' in worksheet and
              '**Review date:** `19-10-2026`' in worksheet and
              '**Decision:** `ACCEPT`' in worksheet and DEFINITION in worksheet)
    # Do not silently change canonical source candidate files if they exist in the repo.
    for name,key in [(ORIGINAL.name,'v04'),(REFINED.name,'v05')]:
        p=ROOT.parents[3]/'themes'/'candidates'/name  # data/corpus_structure/themes/candidates
        # ROOT=data/corpus_structure/semantic_support/contracts/v0_3 ; ROOT.parents[2]=data/corpus_structure
        p=ROOT.parents[2]/'themes'/'candidates'/name
        if p.exists():
            check('project source matches verified snapshot: '+name,digest(p)==PINS[key])
    # Full global aggregation regression: 198 states using the pre-existing v0.3 tests' cases.
    global_errors=[]
    for typ in ('INQUIRY','PROPOSITION'):
        counts['global_aggregation'] += 1
        if aggregate(typ,'CONTEXT_REQUIRED',[],None,None)!='CONTEXT_REQUIRED': global_errors.append((typ,'context'))
    for statuses in itertools.product(('SUPPORTED','NOT_ESTABLISHED'),repeat=4):
        counts['global_aggregation'] += 1
        if aggregate('INQUIRY','SUFFICIENT',statuses,'PRESENT',None)!='CHALLENGES':global_errors.append(('inquiry_challenge',statuses))
        n=statuses.count('SUPPORTED')
        for rel in (('RELATED','UNRELATED') if n==0 else (None,)):
            counts['global_aggregation'] += 1
            expected='DIRECT_SUPPORT' if n==4 else ('QUALIFIED_SUPPORT' if n else ('RELATED_ONLY' if rel=='RELATED' else 'NO_SUPPORT'))
            if aggregate('INQUIRY','SUFFICIENT',statuses,'ABSENT',rel)!=expected:
                global_errors.append(('inquiry_normal',statuses,rel))
    for statuses in itertools.product(('SUPPORTED','CHALLENGED','NOT_ESTABLISHED'),repeat=4):
        counts['global_aggregation'] += 1
        if aggregate('PROPOSITION','SUFFICIENT',statuses,'PRESENT',None)!='CHALLENGES':global_errors.append(('proposition_theme_challenge',statuses))
        for rel in (('RELATED','UNRELATED') if 'SUPPORTED' not in statuses and 'CHALLENGED' not in statuses else (None,)):
            counts['global_aggregation'] += 1
            exp=('CHALLENGES' if 'CHALLENGED' in statuses else
                 ('DIRECT_SUPPORT' if statuses.count('SUPPORTED')==4 else
                  ('QUALIFIED_SUPPORT' if 'SUPPORTED' in statuses else ('RELATED_ONLY' if rel=='RELATED' else 'NO_SUPPORT'))))
            if aggregate('PROPOSITION','SUFFICIENT',statuses,'ABSENT',rel)!=exp:
                global_errors.append(('proposition_normal',statuses,rel))
    check('frozen global policy aggregation regression',not global_errors,f'{counts["global_aggregation"]} cases; failures={len(global_errors)}')
    group_cases=[('INQUIRY',['SUPPORTED','NOT_ESTABLISHED'],'SUPPORTED'),
                 ('INQUIRY',['NOT_ESTABLISHED','NOT_ESTABLISHED'],'NOT_ESTABLISHED'),
                 ('PROPOSITION',['SUPPORTED','CHALLENGED'],'SUPPORTED'),
                 ('PROPOSITION',['CHALLENGED','CHALLENGED'],'CHALLENGED'),
                 ('PROPOSITION',['CHALLENGED','NOT_ESTABLISHED'],'NOT_ESTABLISHED'),
                 ('PROPOSITION',['NOT_ESTABLISHED','NOT_ESTABLISHED'],'NOT_ESTABLISHED')]
    group_errors=[]
    for typ,statuses,expected in group_cases:
        counts['global_one_of']+=1
        if group_status(typ,statuses)!=expected:group_errors.append((typ,statuses))
    check('ONE_OF policy regression (even though wisdom has none)',not group_errors,
          f'{counts["global_one_of"]} cases; failures={len(group_errors)}')
    workflow_cases=[('C0','CONTEXT_REQUIRED',False,'CONTEXT_ESCALATION_REQUIRED'),
                    ('C1','CONTEXT_REQUIRED',False,'CONTEXT_ESCALATION_REQUIRED'),
                    ('C2','CONTEXT_REQUIRED',False,'HUMAN_REVIEW'),
                    ('C0','DIRECT_SUPPORT',False,'RESOLVED'),
                    ('C1','QUALIFIED_SUPPORT',False,'RESOLVED'),
                    ('C2','NO_SUPPORT',False,'RESOLVED'),
                    ('C1','DIRECT_SUPPORT',True,'HUMAN_REVIEW')]
    wf_errors=[]
    for level,label,unresolved,expected in workflow_cases:
        counts['workflow'] += 1
        if workflow(level,label,unresolved)!=expected:wf_errors.append((level,label,unresolved))
    check('workflow transitions regression',not wf_errors,f'{counts["workflow"]} cases; failures={len(wf_errors)}')
    # Exhaustive wisdom state coverage: all F1/F2 support arrangements, challenge and relevance.
    wisdom_errors=[]
    positive_errors=[]
    for statuses in itertools.product(('SUPPORTED','NOT_ESTABLISHED'),repeat=2):
        for challenge in ('ABSENT','PRESENT'):
            for relevance in (('RELATED','UNRELATED') if challenge=='ABSENT' and statuses==('NOT_ESTABLISHED','NOT_ESTABLISHED') else (None,)):
                counts['wisdom_aggregation']+=1
                expected=('CHALLENGES' if challenge=='PRESENT' else
                         ('DIRECT_SUPPORT' if statuses==('SUPPORTED','SUPPORTED') else
                          ('QUALIFIED_SUPPORT' if 'SUPPORTED' in statuses else
                           ('RELATED_ONLY' if relevance=='RELATED' else 'NO_SUPPORT'))))
                got=aggregate('INQUIRY','SUFFICIENT',statuses,challenge,relevance)
                if got!=expected: wisdom_errors.append((statuses,challenge,relevance,expected,got))
                row,ctx=make_row(statuses,challenge=challenge,relevance=relevance)
                counts['record_positive']+=1
                errs=validate_record(row,PINS['policy'],PINS['wisdom'],ctx)
                if errs:positive_errors.append((row,errs))
    check('wisdom two-facet exhaustive aggregation',not wisdom_errors,
          f'{counts["wisdom_aggregation"]} states; failures={len(wisdom_errors)}')
    context_errors=[]
    for level,reason in itertools.product(('C0','C1','C2'),ALLOWED_REASON_CODES):
        counts['wisdom_context']+=1
        row,ctx=make_row([],level=level,reason=reason)
        if row['final_label']!='CONTEXT_REQUIRED' or row['workflow_state']!=workflow(level,'CONTEXT_REQUIRED'):
            context_errors.append((level,reason))
        counts['record_positive']+=1
        errs=validate_record(row,PINS['policy'],PINS['wisdom'],ctx)
        if errs:positive_errors.append((row,errs))
    check('wisdom context gate + six reason codes at C0-C2',not context_errors,
          f'{counts["wisdom_context"]} cases; failures={len(context_errors)}')
    check('valid synthetic output records accepted',not positive_errors,
          f'{counts["record_positive"]} cases; failures={len(positive_errors)}')
    # Deliberate invalid variants; the validator must reject every one.
    good,ctx=make_row(('SUPPORTED','SUPPORTED'))
    bad=[]
    def mutated(label,modify):
        row=copy.deepcopy(good)
        modify(row)
        bad.append((label,row,ctx))
    mutated('missing field', lambda r:r.pop('context_reason_code'))
    mutated('wrong policy hash',lambda r:r.__setitem__('global_policy_sha256','0'*64))
    mutated('wrong contract hash',lambda r:r.__setitem__('theme_contract_sha256','0'*64))
    mutated('wrong theme',lambda r:r.__setitem__('theme_id','wrong_theme'))
    mutated('wrong final label',lambda r:r.__setitem__('final_label','QUALIFIED_SUPPORT'))
    mutated('unknown facet id',lambda r:r['facet_judgments'][1].__setitem__('facet_id','F3'))
    mutated('duplicate facet id',lambda r:r['facet_judgments'][1].__setitem__('facet_id','F1'))
    mutated('missing facet',lambda r:r['facet_judgments'].pop())
    mutated('illegal facet CHALLENGED',lambda r:r['facet_judgments'][0].__setitem__('relation','CHALLENGED'))
    mutated('unsupported fabricated span',lambda r:r['facet_judgments'][0].__setitem__('evidence_span','not actually in context'))
    mutated('SUPPORTED span omitted',lambda r:r['facet_judgments'][0].__setitem__('evidence_span',None))
    mutated('relevance supplied despite support',lambda r:r.__setitem__('theme_relevance','RELATED'))
    mutated('reason present despite sufficient context',lambda r:r.__setitem__('context_reason_code','ANAPHORA_DEIXIS'))
    mutated('invalid workflow',lambda r:r.__setitem__('workflow_state','HUMAN_REVIEW'))
    nonest,ctx2=make_row(('NOT_ESTABLISHED','SUPPORTED'))
    nonest['facet_judgments'][0]['evidence_span']='synthetic F1 evidence'
    bad.append(('NOT_ESTABLISHED has evidence',nonest,ctx2))
    challenged,ctx3=make_row(('SUPPORTED','SUPPORTED'),challenge='PRESENT')
    challenged['theme_level_challenge_target']=None
    bad.append(('missing challenge target',challenged,ctx3))
    challenged,ctx3=make_row(('SUPPORTED','SUPPORTED'),challenge='PRESENT')
    challenged['theme_level_challenge_evidence_span']='fabricated challenge'
    bad.append(('fabricated theme-challenge span',challenged,ctx3))
    for label,modifier in [('reason missing',lambda r:r.__setitem__('context_reason_code',None)),
                           ('facet judgments nonempty',lambda r:r.__setitem__('facet_judgments',[{'facet_id':'F1'}])),
                           ('theme challenge nonnull',lambda r:r.__setitem__('theme_level_challenge','ABSENT')),
                           ('relevance nonnull',lambda r:r.__setitem__('theme_relevance','RELATED')),
                           ('wrong context workflow',lambda r:r.__setitem__('workflow_state','RESOLVED'))]:
        row,c=make_row([],reason='ELLIPTICAL_REPLY')
        modifier(row);bad.append((label,row,c))
    rejection_errors=[]
    for label,row,c in bad:
        counts['record_rejections']+=1
        if not validate_record(row,PINS['policy'],PINS['wisdom'],c): rejection_errors.append(label)
    check('invalid synthetic records rejected',not rejection_errors,
          f'{counts["record_rejections"]} negative cases; missed={rejection_errors}')

    failed=[c for c in checks if c['status']=='FAIL']
    summary={'validation_status':'PASS' if not failed else 'FAIL',
             'contract_definition':DEFINITION,
             'sha256':actual,
             'check_counts':{'passed':len(checks)-len(failed),'failed':len(failed),'total':len(checks)},
             'test_counts':counts,
             'failed_checks':[c['name'] for c in failed],
             'checks':checks,
             'environment':{'host':socket.gethostname(),'os':platform.platform(),'python':sys.version.split()[0]},
             'scope':'structural/hash/provenance and synthetic deterministic-policy compatibility only; no passage/LLM semantic evaluation; no freeze approval'}
    VAL.mkdir(parents=True,exist_ok=True)
    own_report.write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    report=VAL/('report_'+args.tag+'.md')
    lines=['# P1A v0.5.3 Human Wisdom v0.3 — Step 3 Validation','',
           '**Status:** '+summary['validation_status'],
           '**Scope:** Structural, source-provenance, exact-byte hash, policy-regression and synthetic deterministic tests. No target passages are judged.','',
           '## Integrity SHA-256', '']
    for key in ('policy','rhetoric','wisdom','v04','v05','worksheet'):
        lines.append(f'- {key}: `{actual.get(key,"MISSING")}`')
    lines+=['','## Results', '']
    for c in checks:
        lines.append(f'- {c["status"]} — {c["name"]}'+(f' ({c["detail"]})' if c['detail'] else ''))
    lines+=['','## Synthetic tests', '']
    lines.extend(f'- {k}: {v}' for k,v in counts.items())
    lines+=['','## Interpretation', '',
            ('Passed checks make the candidate eligible for separate human freeze signoff, **not already frozen**.'
             if not failed else 'Do not freeze; correct failures before a separate signoff.'),
            'These checks do not demonstrate actual passage-level accuracy, philosophical correctness or held-out generalization.','']
    report.write_text('\n'.join(lines),encoding='utf-8')
    print('Validation:',summary['validation_status'])
    print('Structural checks:',f'{len(checks)-len(failed)}/{len(checks)} passed')
    for k,v in counts.items():print(k+':',v)
    if failed:
        print('Failures:')
        for c in failed: print(' -',c['name'],c['detail'])
    print('JSON report:',own_report)
    print('Markdown report:',report)
    return 0 if not failed else 1

if __name__=='__main__':
    sys.exit(main())
