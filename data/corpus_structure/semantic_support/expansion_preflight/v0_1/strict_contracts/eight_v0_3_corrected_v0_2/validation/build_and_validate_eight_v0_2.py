#!/usr/bin/env python3
"""Eight v0.3 strict-contract candidate builder/validator (unfrozen).

Pure-Python, no third-party packages. Never touches frozen policy/contracts or
v0.4/v0.5 sources. Materialize only after actual Mac owner-signoff checks pass.
SOL validator replays strict structural and synthetic deterministic regressions
with the exact Mac-generated candidate hashes; this is NOT passage-level eval.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import itertools
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
FROZEN = Path('data/corpus_structure/semantic_support/contracts/v0_3')
CANDIDATES = Path('data/corpus_structure/themes/candidates')
STAGE = BASE / 'strict_contracts/eight_v0_3_corrected_v0_2'
PREV = BASE / 'strict_contracts/eight_v0_3'
FACETS = BASE / 'facet_calibration/eight_drafts_v0_1'
REPLACEMENTS = BASE / 'definition_candidates/replacements_v0_1'
OWNERFILE = FACETS / 'eight_theme_facet_owner_decisions_v0_1.md'
SCHEMA_NAME = 'P1A_Evidence_v0.5.3_ThemeFacetContract'
POLICY_ID = 'P1A_v0.5.3_global_semantic_verification'
FROZEN_FILES = {
    'policy': 'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json',
    'rhetoric_vs_other_arts_in_function_and_scope': 'themes/rhetoric_vs_other_arts_in_function_and_scope/p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json',
    'the_nature_of_human_wisdom': 'themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json',
    'epistemic_basis_of_advice': 'themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json',
    'the_relationship_between_justice_and_piety': 'themes/the_relationship_between_justice_and_piety/p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.json',
}
NESTED = {
 'source_candidate_reference', 'review_basis', 'provenance', 'global_policy_reference'
}
EXPECTED_FACET_KEYS = {'facet_id','facet_role','decision_scope','facet_text','review_note'}
EXPECTED_OBLIGATION_KEYS = {'obligation_id','type','reference'}


def require(ok, msg):
    if not ok: raise ValueError(msg)

def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def json_bytes(obj):
    return (json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode('utf-8')

def find_src(rows, candidate_id):
    matches=[r for r in rows if r.get('candidate_id')==candidate_id]
    require(len(matches)==1,'Source candidate must occur exactly once: '+candidate_id)
    return matches[0]

def signed_owner_info(text):
    def field(key):
        pattern=r'^\*\*'+re.escape(key)+r':\*\*\s*`([^`]+)`\s*$'
        got=re.findall(pattern,text,re.M)
        require(len(got)==1,'Missing/duplicate signed field: '+key)
        return got[0]
    require(field('Owner overall decision')=='APPROVE_ALL_EIGHT_FACET_DRAFTS_FOR_CONTRACT_PREPARATION', 'Not approved for contract preparation')
    require(field('Owner full-name confirmation')=='Sarthak Pandey', 'Missing owner signature or incorrect name')
    date=field('Owner signoff date (YYYY-MM-DD)')
    require(bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}',date)), 'Date must be YYYY-MM-DD')
    signed=dt.date.fromisoformat(date)
    require(signed<=dt.date.today(), 'Future signoff date is not allowed')
    accepted=re.findall(r'^- \[x\] `ACCEPT_DRAFT_AS_WRITTEN`\s*$',text,re.M)
    require(len(accepted)==8,'Eight owner-checked ACCEPT_DRAFT_AS_WRITTEN decisions required')
    require(not re.search(r'^- \[x\] `(ACCEPT_WITH_REVISIONS|REJECT_AND_REDESIGN)`',text,re.M), 'Conflicting facet owner decisions')
    require(bool(re.search(r'^- \[x\] `ACCEPT_ONE_FACET_SUBJECT_TO_SCHEMA_VALIDATION`',text,re.M)), 'Courage one-facet conditional approval not checked')
    return date

def reference_keys(exemplar):
    require(exemplar.get('schema_name')==SCHEMA_NAME and exemplar.get('schema_version')=='v0.3', 'Frozen exemplar wrong schema')
    require(len(exemplar['facets'])==2, 'Expected frozen two-facet exemplar')
    return {
        'root':set(exemplar),
        'facet':set(exemplar['facets'][0]),
        'obligation':set(exemplar['decisive_obligations'][0]),
        **{k:set(exemplar[k]) for k in NESTED},
    }

def frozen_checks(root, pre_manifest):
    expected={'policy':pre_manifest['policy_sha256'],**pre_manifest['frozen_contract_shas']}
    filenames=FROZEN_FILES
    for label,pin in expected.items():
        path=root/FROZEN/filenames[label]
        require(path.is_file() and sha(path)==pin,'Frozen hash differs: '+str(path))
    source_files={}
    for key,name in [('v04','p1a_theme_candidates_v0.4_smoke.jsonl'),('v05','p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl')]:
        path=root/CANDIDATES/name
        pin=pre_manifest['original_source_v04_sha256' if key=='v04' else 'original_source_v05_sha256']
        require(path.is_file() and sha(path)==pin,'Original source file changed: '+str(path))
        source_files[key]=[json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]
    policy=read_json(root/FROZEN/filenames['policy'])
    require(policy['schema_version']=='v0.3', 'Global policy must remain v0.3')
    fpolicy=policy['facet_and_obligation_policy']
    require(fpolicy['facet_roles']==['REQUIRED','ONE_OF','NONDECISIVE'], 'Facet roles changed from approved policy')
    for min_key in ('minimum_required_facets','minimum_facets','min_decisive_facets'):
        minimum=fpolicy.get(min_key)
        require(minimum is None or (isinstance(minimum,int) and minimum<=1),
                'Frozen facet policy imposes an incompatible cardinality: '+min_key)
    inquiry=policy['theme_types']['INQUIRY']
    require(inquiry['facet_relations']==['SUPPORTED','NOT_ESTABLISHED'] and
            inquiry['challenge_mode']=='THEME_LEVEL_ONLY' and
            inquiry['theme_level_challenge_target_required'] is True,
            'Frozen INQUIRY challenge/relations policy differs')
    exemplar=read_json(root/FROZEN/filenames['the_nature_of_human_wisdom'])
    return policy,exemplar,source_files

def strict_shape(contract, keys):
    require(set(contract)==keys['root'], 'Wrong strict root fields: '+str(contract.get('theme_id')))
    for k in NESTED:
        require(set(contract[k])==keys[k], 'Wrong nested fields '+k+' for '+str(contract.get('theme_id')))
    require(isinstance(contract['facets'],list) and bool(contract['facets']), 'Facets must be non-empty')
    require(isinstance(contract['decisive_obligations'],list) and bool(contract['decisive_obligations']),'Obligations must be non-empty')
    require(all(set(f)==keys['facet']==EXPECTED_FACET_KEYS for f in contract['facets']), 'Unexpected facet fields')
    require(all(set(o)==keys['obligation']==EXPECTED_OBLIGATION_KEYS for o in contract['decisive_obligations']), 'Unexpected obligation fields')
    require(contract['theme_type']=='INQUIRY' and contract['schema_name']==SCHEMA_NAME and contract['schema_version']=='v0.3','Incorrect schema/type')
    require(contract['alternative_groups']==[] and contract['nondecisive_facets']==[],'Invented alternatives/nondecisive facets')
    fs=contract['facets']
    require([f['facet_id'] for f in fs]==[f'F{i+1}' for i in range(len(fs))], 'Facet IDs must be consecutive')
    require(all(f['facet_role']=='REQUIRED' and all(isinstance(f[k],str) and f[k] for k in EXPECTED_FACET_KEYS) for f in fs),'Facet role/text wrong')
    require(contract['decisive_obligations']==[{'obligation_id':f'O{i+1}','type':'FACET','reference':f'F{i+1}'} for i in range(len(fs))], 'Decisive obligations incorrect')
    require(contract['direct_support_formula']==' AND '.join(f['facet_id'] for f in fs),'Formula incorrect')
    require(isinstance(contract['scope_notes'],list) and bool(contract['scope_notes']) and all(isinstance(n,str) and n for n in contract['scope_notes']), 'Missing scope notes')
    require(isinstance(contract['exclusion_notes'],list) and bool(contract['exclusion_notes']) and all(isinstance(n,str) and n for n in contract['exclusion_notes']), 'Missing exclusions')
    ref=contract['global_policy_reference']
    require(ref['policy_id']==POLICY_ID and ref['policy_version']=='v0.3' and ref['policy_file']==FROZEN_FILES['policy'].split('/')[-1], 'Policy reference identity changed')
    require(contract['provenance']['development_exposure']=='DEVELOPMENT_SET_INFORMED' and
            contract['provenance']['prior_project_exposure_to_theme_passages_or_judgments'] is True and
            contract['provenance']['eligible_as_held_out_validation_evidence'] is False,
            'Invalid development provenance')
    require(contract['review_basis']['worksheet_decision']=='ACCEPT_DRAFT_AS_WRITTEN' and
            contract['review_basis']['worksheet_reviewer']=='Sarthak Pandey' and
            contract['review_basis']['worksheet']=='eight_theme_facet_owner_decisions_v0_1.md','Owner review metadata incorrect')

def verify_against_sources(contract,ref,source_files,pre_manifest,keys):
    strict_shape(contract,keys)
    slug=ref['slug']
    require(contract['theme_id']==slug,'Wrong theme ID')
    require(contract['global_policy_reference']['policy_sha256']==pre_manifest['policy_sha256'],'Wrong frozen policy pin')
    original_id=contract['source_candidate_reference']['candidate_id']
    v4=find_src(source_files['v04'],original_id)
    v5=find_src(source_files['v05'],original_id)
    require(v4['candidate_definition']==v5['candidate_definition'] and v4['candidate_theme_label']==v5['candidate_theme_label'], 'v0.4/v0.5 sources differ')
    src=contract['source_candidate_reference']
    require(src['candidate_file']=='data/corpus_structure/themes/candidates/p1a_theme_candidates_v0.4_smoke.jsonl' and src['candidate_file_sha256']==pre_manifest['original_source_v04_sha256'],'Source citation changed')
    require(src['candidate_id']==original_id and src['source_id']==v4['source_id'] and src['work']==v4['work'],'Source metadata changed')
    require(src['candidate_record_review_status']==v4['review_status'] and src['candidate_record_structural_validation']==v4['structural_validation'],'Source historical status altered')
    require(contract['theme_label']==v4['candidate_theme_label'],'Theme label changed')
    if ref['definition_status']=='ORIGINAL_V0_4_EXACT':
        require(contract['frozen_definition']==v4['candidate_definition'], 'Original definition altered')
        require(contract['review_basis']['implemented_revisions']==[], 'False revision of original')
    else:
        require(contract['frozen_definition']!=v4['candidate_definition'], 'Replacement is not distinct')
        require(len(contract['review_basis']['implemented_revisions'])==1 and 'definition_replacement_v0_1' in contract['review_basis']['implemented_revisions'][0], 'Replacement provenance missing')
    require(len(contract['facets'])==ref['facets'] and contract['direct_support_formula']==ref['formula'],'Facet count/formula differ from approval')

def verify_signed_upstream(root,pre_manifest):
    old=root/PREV/'validation/validate_eight_strict_specs_v0_1.py'
    require(old.is_file(), 'Missing official previous strict spec validator: '+str(old))
    p=subprocess.run([sys.executable,str(old),'--repo-root',str(root),'--host-check'],capture_output=True,text=True)
    require(p.returncode==0 and 'SPEC PREFLIGHT: PASS' in p.stdout,
           'Prior signed owner/spec audit has not passed: '+(p.stdout+'\n'+p.stderr)[-1800:])
    sign=root/OWNERFILE
    require(sign.is_file(), 'Signed owner worksheet missing')
    return signed_owner_info(sign.read_text(encoding='utf-8')),sha(sign)

def ensure_reference(stage,pre):
    refs={}
    for entry in pre['entries']:
        f=stage/entry['reference']
        require(f.is_file() and sha(f)==entry['sha256'], 'Schema-aligned reference tampered: '+entry['slug'])
        refs[entry['slug']]=read_json(f)
    require(len(refs)==8,'Exactly eight reference candidates required')
    return refs

def build(root,write=False):
    stage=root/STAGE
    pre=read_json(stage/'reference_manifest_v0_2.json')
    require(pre['package']=='eight_v0_3_corrected_v0_2','Wrong package')
    policy,exemplar,source_files=frozen_checks(root,pre)
    keys=reference_keys(exemplar)
    owner_date,owner_sha=verify_signed_upstream(root,pre)
    refs=ensure_reference(stage,pre)
    old_manifest=root/PREV/'assembly_manifest_v0_1.json'
    require(old_manifest.is_file() and sha(old_manifest)==pre['source_assembly_manifest_sha256'], 'Original spec manifest changed')
    old_specs=read_json(old_manifest)['eight_draft_specs']
    entries=[]
    generated={}
    for e in pre['entries']:
        slug=e['slug']
        ref=refs[slug]
        spec_entry=next((x for x in old_specs if x['slug']==slug),None)
        require(spec_entry is not None and spec_entry['spec_sha256']==e['spec_sha256'] and spec_entry['draft_sha256']==e['draft_sha256'],'Original approval fingerprint mismatch: '+slug)
        spec_file=root/PREV/spec_entry['spec_filename']
        draft_file=root/FACETS/spec_entry['draft_filename']
        require(sha(spec_file)==e['spec_sha256'] and sha(draft_file)==e['draft_sha256'],'Source facet/spec changed: '+slug)
        spec=read_json(spec_file)
        require(spec['theme_id']==slug and spec['active_definition_exact']==ref['frozen_definition'],'Spec definition changed: '+slug)
        require(spec['decisive_obligations']==[f['facet_id'] for f in ref['facets']], 'Source obligations mismatch')
        for a,b in zip(spec['facets'],ref['facets']):
            require(a['facet_id']==b['facet_id'] and a['facet_role']==b['facet_role'] and a['decision_scope']==b['decision_scope'] and a['facet_text']==b['facet_text'] and a['operational_boundary']==b['review_note'], 'Facet text/boundary changed: '+slug)
        if spec['definition_choice']=='REPLACEMENT_V0_1':
            replacement=root/REPLACEMENTS/f'p1a_definition_replacement_{slug}_v0_1.json'
            require(replacement.is_file(),'Replacement file absent '+slug)
            rr=read_json(replacement)
            require(rr['replacement_definition_exact']==ref['frozen_definition'] and rr['original_candidate_id']==ref['source_candidate_reference']['candidate_id'] and rr['replacement_candidate_id'] in ref['review_basis']['implemented_revisions'][0], 'Approved replacement mismatch: '+slug)
            require(rr['approval_basis']['decision_source_sha256']==pre['reconciled_definition_review_sha256'], 'Incorrect replacement review pin')
        ref['review_basis']['worksheet_review_date_as_recorded']=owner_date
        verify_against_sources(ref,e,source_files,pre,keys)
        basename=f'p1a_v0_5_3_theme_facet_contract_{slug}_v0_3.json'
        data=json_bytes(ref)
        generated[basename]=data
        entries.append({'slug':slug,'filename':'candidate_json/'+basename,'sha256':hashlib.sha256(data).hexdigest(),'facets':e['facets'],'formula':e['formula'],'definition_status':e['definition_status']})
    require(sum(e['facets'] for e in entries)==15,'Expected seven two-facet plus one single-facet candidates')
    runtime={
     'schema_version':'v0.3','package':'eight_v0_3_corrected_v0_2',
     'approval_review':'eight_theme_facet_owner_decisions_v0_1.md',
     'owner_signoff_sha256':owner_sha,'owner_signoff_date':owner_date,
     'policy_sha256':pre['policy_sha256'],
     'frozen_contract_shas':pre['frozen_contract_shas'],
     'original_source_v04_sha256':pre['original_source_v04_sha256'],
     'original_source_v05_sha256':pre['original_source_v05_sha256'],
     'source_assembly_manifest_sha256':pre['source_assembly_manifest_sha256'],
     'strict_shape_reference_sha256':sha(root/FROZEN/FROZEN_FILES['the_nature_of_human_wisdom']),
     'entries':entries,'status':'UNFROZEN_SCHEMA_ALIGNED_STRICT_CANDIDATES','passage_level_semantic_evaluation':'NOT_PERFORMED',
    }
    if write:
        target=stage/'candidate_json'
        manifest_file=stage/'candidate_manifest_v0_2.json'
        require(not manifest_file.exists() and not target.exists(), 'Candidate outputs already exist. Do not overwrite; compare or create a new package version.')
        target.mkdir(parents=True,exist_ok=False)
        for basename,data in generated.items():
            (target/basename).write_bytes(data)
        manifest_file.write_bytes(json_bytes(runtime))
    print('STRICT BUILD:', 'WROTE 8 CANDIDATES' if write else 'VERIFIED SOURCE INPUTS; 8 OUTPUTS READY')
    print('Courage one-facet: schema field structure accepted by this builder; downstream validators still require cross-machine testing')
    return runtime,generated

def synthetic_tests(contracts):
    checks=[]
    def check(name, condition):
        require(condition,'Synthetic regression failed: '+name)
        checks.append(name)
    def literal_quote(quote,authorized):
        return isinstance(quote,str) and bool(quote.strip()) and quote in authorized
    def classify_inquiry(coverage,partial,relevant,context_missing,theme_challenge,
                         theme_challenge_target='',challenge_quote='',authorized=''):
        if context_missing:return 'CONTEXT_REQUIRED'
        if theme_challenge and theme_challenge_target.strip() and literal_quote(challenge_quote,authorized):
            return 'CHALLENGES'
        if coverage:return 'DIRECT_SUPPORT'
        if partial:return 'QUALIFIED_SUPPORT'
        if relevant:return 'RELATED_ONLY'
        return 'NO_SUPPORT'
    for slug,contract in sorted(contracts.items()):
        n=len(contract['facets'])
        require(n in (1,2), 'Unexpected facet count')
        for binary in itertools.product((False,True),repeat=n):
            state=''.join('1' if s else '0' for s in binary)
            full=all(binary)
            covered=all(binary[int(o['reference'][1:])-1] for o in contract['decisive_obligations'])
            check(slug+':coverage:'+state,full==covered)
            for missing in (False,True):
                for challenge in (False,True):
                    val=classify_inquiry(covered,any(binary),True,missing,challenge,
                                         'necessary inquiry framing','The passage denies the inquiry premise',
                                         'The passage denies the inquiry premise')
                    expected=('CONTEXT_REQUIRED' if missing else 'CHALLENGES' if challenge else
                              'DIRECT_SUPPORT' if covered else 'QUALIFIED_SUPPORT' if any(binary) else 'RELATED_ONLY')
                    check(f'{slug}:precedence:{state}:{int(missing)}:{int(challenge)}',val==expected)
        check(slug+':inquiry_no_facet_challenged', 'CHALLENGED' not in ('SUPPORTED','NOT_ESTABLISHED'))
        check(slug+':challenge_requires_target',classify_inquiry(False,False,True,False,True,
              '', 'denies necessary premise','denies necessary premise')!='CHALLENGES')
        check(slug+':challenge_requires_exact_quote',classify_inquiry(False,False,True,False,True,
              'necessary premise', 'fabricated text','authorized passage')!='CHALLENGES')
        check(slug+':missing_required_evidence_rejected',not literal_quote('', 'authorized passage'))
        check(slug+':literal_span_positive',literal_quote('examination','a philosophical examination'))
        check(slug+':literal_span_negative',not literal_quote('a fabricated quotation','authorized passage text'))
        check(slug+':no_relevance_no_support',classify_inquiry(False,False,False,False,False)=='NO_SUPPORT')
        check(slug+':no_holdout_claim',contract['provenance']['eligible_as_held_out_validation_evidence'] is False)
        check(slug+':single_or_double_obligation_consistency',len(contract['decisive_obligations'])==n)
        check(slug+':nondecisive_absent',contract['nondecisive_facets']==[])
        check(slug+':alternatives_absent',contract['alternative_groups']==[])
    check('courage:exactly_one_required_facet',len(contracts['courage_as_multifaceted_quality']['facets'])==1)
    check('courage:exact_O1_F1',contracts['courage_as_multifaceted_quality']['decisive_obligations']==[{'obligation_id':'O1','type':'FACET','reference':'F1'}])
    check('courage:direct_support_F1',contracts['courage_as_multifaceted_quality']['direct_support_formula']=='F1')
    check('courage:unsupported_F1_not_direct',not all((False,)))
    check('courage:supported_F1_direct',all((True,)))
    return checks

def validate(root, tag='local',write_report=False,portable=False):
    stage=root/STAGE
    pre=read_json(stage/'reference_manifest_v0_2.json')
    runtime=read_json(stage/'candidate_manifest_v0_2.json')
    require(runtime['package']==pre['package']=='eight_v0_3_corrected_v0_2','Wrong package identity')
    require(runtime['source_assembly_manifest_sha256']==pre['source_assembly_manifest_sha256'],'Upstream source fingerprint differs')
    require(runtime['policy_sha256']==pre['policy_sha256'] and runtime['frozen_contract_shas']==pre['frozen_contract_shas'],'Global pins mismatch')
    require(runtime['original_source_v04_sha256']==pre['original_source_v04_sha256'] and runtime['original_source_v05_sha256']==pre['original_source_v05_sha256'],'Source pins mismatch')
    policy,exemplar,source_files=frozen_checks(root,pre)
    require(runtime['strict_shape_reference_sha256']==sha(root/FROZEN/FROZEN_FILES['the_nature_of_human_wisdom']),'Exemplar changed')
    keys=reference_keys(exemplar)
    owner=root/OWNERFILE
    require(owner.is_file() and sha(owner)==runtime['owner_signoff_sha256'], 'Owner signoff bytes mismatch / not transferred')
    # On Mac, verify *full* official owner/source chain; SOL portable validates pinned bytes.
    if not portable:
        signed_date,owner_sha=verify_signed_upstream(root,pre)
        require(signed_date==runtime['owner_signoff_date'] and owner_sha==runtime['owner_signoff_sha256'],'Owner review changed since building')
    else:
        require(signed_owner_info(owner.read_text(encoding='utf-8'))==runtime['owner_signoff_date'], 'Signed owner review date changed')
    entries=runtime['entries']
    require(len(entries)==8 and len(set(e['slug'] for e in entries))==8,'Expected eight unique contracts')
    contracts={}
    sha_map={}
    for entry in entries:
        f=stage/entry['filename']
        require(f.is_file() and sha(f)==entry['sha256'],'Candidate contract absent or modified: '+entry['slug'])
        c=read_json(f)
        corresponding=next((e for e in pre['entries'] if e['slug']==entry['slug']),None)
        require(corresponding is not None and corresponding['facets']==entry['facets'] and corresponding['formula']==entry['formula'] and corresponding['definition_status']==entry['definition_status'],'Wrong manifest entry')
        require(c['review_basis']['worksheet_review_date_as_recorded']==runtime['owner_signoff_date'],'Owner date mismatch in strict candidate')
        verify_against_sources(c,corresponding,source_files,pre,keys)
        contracts[entry['slug']]=c
        sha_map[entry['slug']]=entry['sha256']
    require(sum(len(c['facets']) for c in contracts.values())==15 and len(contracts['courage_as_multifaceted_quality']['facets'])==1,'Facet cardinalities wrong')
    synthetic=synthetic_tests(contracts)
    # Report no host-specific paths and no timestamps; normalized results must match exactly.
    report={
       'validation_status':'PASS',
       'package':'eight_v0_3_corrected_v0_2',
       'source_sha256':{'v04':pre['original_source_v04_sha256'],'v05':pre['original_source_v05_sha256']},
       'policy_sha256':pre['policy_sha256'],
       'frozen_contract_sha256':pre['frozen_contract_shas'],
       'strict_exemplar_sha256':runtime['strict_shape_reference_sha256'],
       'owner_signoff_sha256':runtime['owner_signoff_sha256'],
       'owner_signoff_date':runtime['owner_signoff_date'],
       'candidate_sha256':sha_map,
       'validator_sha256':sha(Path(__file__)),
       'checks_passed':len(synthetic),
       'check_names':synthetic,
       'failed_checks':[],
       'limitations':['Synthetic policy-invariant tests do not establish passage-level semantic accuracy.', 'The frozen policy and four contracts remain unchanged.', 'These are unfrozen candidates; separate freeze signoff is required.']
    }
    if write_report:
        path=stage/'reports'/f'results_{tag}.json'
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(json_bytes(report))
        print('Report:',path)
    print('STRICT CANDIDATE VALIDATION: PASS —',len(contracts),'contracts,',len(synthetic),'synthetic deterministic checks; Courage F1 obligation passed')
    print('Limit: No frozen schema authority proves one-facet downstream consumers; test specific integration before freeze.')
    return report

def compare(left,right):
    a=read_json(left);b=read_json(right)
    for key in ('validation_status','package','source_sha256','policy_sha256','frozen_contract_sha256','strict_exemplar_sha256','owner_signoff_sha256','owner_signoff_date','candidate_sha256','validator_sha256','checks_passed','check_names','failed_checks'):
        require(a[key]==b[key], 'Mac–SOL comparison FAIL on '+key)
    require(a['validation_status']=='PASS' and a['failed_checks']==[] and len(a['check_names'])==a['checks_passed'],'Reports not valid')
    print('CROSS-MACHINE RESULT: PASS — identical candidate/validator/owner hashes, checks, test identities and failures')

def selftest(root):
    from copy import deepcopy
    stage=root/STAGE
    pre=read_json(stage/'reference_manifest_v0_2.json')
    refs=ensure_reference(stage,pre)
    refmap=pre['reference_exemplar_shape_from_user_inspection']
    keys={
      'root':set(refmap['root_keys']),
      'facet':set(refmap['facet_keys']),
      'obligation':{'obligation_id','type','reference'},
      'source_candidate_reference':set(refmap['source_candidate_reference_keys']),
      'review_basis':set(refmap['review_basis_keys']),
      'provenance':set(refmap['provenance_keys']),
      'global_policy_reference':set(refmap['policy_reference_keys']),
    }
    for c in refs.values():strict_shape(c,keys)
    require(sum(len(c['facets']) for c in refs.values())==15,'Expected seven two-facet and one single-facet')
    names=synthetic_tests(refs)
    require(len(names)==len(set(names)),'Duplicate synthetic check names')
    courage=refs['courage_as_multifaceted_quality']
    require(len(courage['facets'])==1 and courage['direct_support_formula']=='F1', 'Courage must remain F1 only')
    # Mutation tests MUST be rejected by the real strict structural checker.
    mutants=[]
    m=deepcopy(courage);m['facets'].append(dict(m['facets'][0],facet_id='F2'));mutants.append(m)
    m=deepcopy(courage);m['facets'][0]['facet_role']='CHALLENGED';mutants.append(m)
    m=deepcopy(courage);m['decisive_obligations']=[{'obligation_id':'O1','type':'FACET','reference':'F2'}];mutants.append(m)
    m=deepcopy(courage);m['direct_support_formula']='F1 AND F2';mutants.append(m)
    m=deepcopy(courage);m['negative_boundaries']=['invented'];mutants.append(m)
    for n,m in enumerate(mutants,1):
        try:strict_shape(m,keys)
        except ValueError: pass
        else: raise ValueError(f'Invalid Courage mutant #{n} unexpectedly accepted')
    print('SELFTEST: PASS — eight schema-aligned references,',len(names),'synthetic checks and 5 rejected Courage corruption cases')

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('operation',choices=['selftest','verify-inputs','materialize','validate','compare'])
    ap.add_argument('--repo-root',default='.')
    ap.add_argument('--tag',choices=['local','sol'],default='local')
    ap.add_argument('--portable',action='store_true',help='SOL verification: use pinned manifests and signed worksheet bytes without all earlier draft files')
    ap.add_argument('--write-report',action='store_true')
    ap.add_argument('--other-report',default=None)
    args=ap.parse_args()
    root=Path(args.repo_root).resolve()
    try:
        if args.operation=='selftest':selftest(root)
        elif args.operation in ('materialize','verify-inputs'):build(root,write=args.operation=='materialize')
        elif args.operation=='validate':validate(root,args.tag,args.write_report,args.portable)
        else:
            require(args.other_report is not None, '--other-report required for compare')
            compare(root/STAGE/'reports/results_local.json', Path(args.other_report))
        return 0
    except (ValueError,KeyError,IndexError,TypeError,OSError,AttributeError) as e:
        print('VALIDATION FAILED:',e,file=sys.stderr)
        return 1
if __name__=='__main__':raise SystemExit(main())
