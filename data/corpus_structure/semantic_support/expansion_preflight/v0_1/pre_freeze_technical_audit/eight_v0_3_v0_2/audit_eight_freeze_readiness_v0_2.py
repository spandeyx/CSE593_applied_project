#!/usr/bin/env python3
"""Read-only technical freeze-readiness audit for eight P1A v0.3 candidates.

Does NOT rerun synthetic tests, change frozen files, approve a freeze, or freeze anything.
Reads existing Mac/SOL reports plus SOL-exported v0.3 integration evidence.
Writes only a new report pair within this audit's own reports directory.
"""
from __future__ import annotations
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT=Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1')
STAGE=ROOT/'strict_contracts/eight_v0_3_corrected_v0_2'
AUDIT=ROOT/'pre_freeze_technical_audit/eight_v0_3_v0_2'
GATE=ROOT/'gate_cd_integration/v0_3'
FROZEN=Path('data/corpus_structure/semantic_support/contracts/v0_3')
FACETS=ROOT/'facet_calibration/eight_drafts_v0_1/eight_theme_facet_owner_decisions_v0_1.md'
SOURCE=Path('data/corpus_structure/themes/candidates')
ORIGINALS={
    'rhetoric_vs_other_arts_in_function_and_scope': 'themes/rhetoric_vs_other_arts_in_function_and_scope/p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json',
    'the_nature_of_human_wisdom': 'themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json',
    'epistemic_basis_of_advice': 'themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json',
    'the_relationship_between_justice_and_piety': 'themes/the_relationship_between_justice_and_piety/p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.json',
}
RESULT_FIELDS=('validation_status','package','source_sha256','policy_sha256','frozen_contract_sha256',
               'strict_exemplar_sha256','owner_signoff_sha256','owner_signoff_date','candidate_sha256',
               'validator_sha256','checks_passed','check_names','failed_checks')


def digest(p:Path)->str:
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''):
            h.update(chunk)
    return h.hexdigest()


def json_obj(p:Path):
    return json.loads(p.read_text(encoding='utf-8'))


def run(repo:Path):
    checks=[]
    blockers=[]
    facts={}
    def test(key, action):
        try:
            detail=action()
            checks.append({'id':key,'status':'PASS','detail':detail})
            return True
        except Exception as e:
            message=f'{type(e).__name__}: {e}'
            checks.append({'id':key,'status':'BLOCKED','detail':message})
            blockers.append({'gate':key,'reason':message})
            return False
    def need(cond,message):
        if not cond:raise ValueError(message)

    pre=None; candidate=None; candidates={}; local=None; sol=None; evidence=None; live=None
    def source_pins():
        nonlocal pre,candidate
        pre=json_obj(repo/STAGE/'reference_manifest_v0_2.json')
        candidate=json_obj(repo/STAGE/'candidate_manifest_v0_2.json')
        need(pre['package']==candidate['package']=='eight_v0_3_corrected_v0_2','Wrong stage/package identity')
        need(candidate['status']=='UNFROZEN_SCHEMA_ALIGNED_STRICT_CANDIDATES','Candidate state changed unexpectedly')
        need(candidate['policy_sha256']==pre['policy_sha256'],'Candidate/policy pin disagreement')
        need(candidate['frozen_contract_shas']==pre['frozen_contract_shas'],'Frozen contract pins disagree')
        need(candidate['owner_signoff_sha256'] and candidate['owner_signoff_date'],'Missing owner approval reference')
        need(len(pre['entries'])==len(candidate['entries'])==8,'Expected exactly eight manifest entries')
        return 'Original reference and generated candidate manifests agree on shared identities; candidates remain unfrozen'
    if not test('MANIFEST_IDENTITIES',source_pins):
        return summarize(repo,checks,blockers,facts)

    def fixed_bytes():
        paths={'policy':(repo/FROZEN/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json',pre['policy_sha256'])}
        paths.update({slug:(repo/FROZEN/name,pre['frozen_contract_shas'][slug]) for slug,name in ORIGINALS.items()})
        paths['source_v04']=(repo/SOURCE/'p1a_theme_candidates_v0.4_smoke.jsonl',pre['original_source_v04_sha256'])
        paths['source_v05']=(repo/SOURCE/'p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl',pre['original_source_v05_sha256'])
        for label,(p,expected) in paths.items():
            need(p.is_file(),f'Missing frozen/source input {label}: {p}')
            need(digest(p)==expected,f'Frozen/source integrity mismatch: {label}: {p}')
        facts['pinned_policy_sha256']=pre['policy_sha256']
        facts['four_original_contract_sha256']=pre['frozen_contract_shas']
        return '1 frozen policy, 4 frozen contracts, and both source candidate snapshots match existing pins'
    test('FROZEN_AND_SOURCE_BYTES',fixed_bytes)

    def review_pins():
        sheet=repo/FACETS
        need(sheet.is_file(),f'Owner worksheet missing: {sheet}')
        need(digest(sheet)==candidate['owner_signoff_sha256'],'Signed owner worksheet bytes differ from candidate manifest')
        txt=sheet.read_text(encoding='utf-8')
        need('APPROVE_ALL_EIGHT_FACET_DRAFTS_FOR_CONTRACT_PREPARATION' in txt,
             'Recorded owner decision is not approval for contract preparation')
        need('Sarthak Pandey' in txt,'Owner confirmation not found')
        need(len(re.findall(r'^- \[x\] `ACCEPT_DRAFT_AS_WRITTEN`\s*$',txt,re.M))==8,
             'Expected eight already-approved facet decisions')
        need('ACCEPT_ONE_FACET_SUBJECT_TO_SCHEMA_VALIDATION' in txt,
             'Courage conditional one-facet owner approval not recorded')
        review=repo/ROOT/'eight_theme_definition_review_decisions_v0_3.md'
        need(review.is_file(),f'Eight-theme definition decision record missing: {review}')
        need(digest(review)==pre['reconciled_definition_review_sha256'],
             'Definition decision worksheet hash does not match archived approval')
        facts['owner_facet_worksheet_sha256']=candidate['owner_signoff_sha256']
        facts['approved_definition_review_sha256']=pre['reconciled_definition_review_sha256']
        return 'Existing owner-signed facet decisions and eight approved definitions retain exact hashes; no review repeated'
    test('APPROVAL_AND_PROVENANCE',review_pins)

    def candidates_exact():
        ref_by_slug={x['slug']:x for x in pre['entries']}
        ref_slugs=set(ref_by_slug)
        seen=set(); nfacets=0
        for entry in candidate['entries']:
            slug=entry['slug']
            need(slug in ref_slugs and slug not in seen,f'Unexpected/duplicate candidate: {slug}')
            seen.add(slug)
            need(entry['definition_status']==ref_by_slug[slug]['definition_status'],
                 'Approved replacement/original definition status differs: '+slug)
            need(entry['facets']==(1 if slug=='courage_as_multifaceted_quality' else 2),
                 'Unexpected facet count for '+slug)
            need(entry['formula']==('F1' if slug=='courage_as_multifaceted_quality' else 'F1 AND F2'),
                 'Unexpected decisive formula for '+slug)
            p=repo/STAGE/entry['filename']
            need(p.is_file(),f'Missing candidate: {p}')
            need(digest(p)==entry['sha256'],f'Candidate SHA-256 changed: {slug}')
            obj=json_obj(p)
            need(obj['theme_id']==slug,'Theme ID mismatch: '+slug)
            need(obj['schema_version']=='v0.3' and obj['theme_type']=='INQUIRY','Unexpected schema/type: '+slug)
            need(obj['global_policy_reference']['policy_sha256']==pre['policy_sha256'],'Wrong policy identity: '+slug)
            need(obj['provenance']['eligible_as_held_out_validation_evidence'] is False,'Incorrect held-out provenance: '+slug)
            fs=obj['facets']; nfacets+=len(fs)
            need(len(fs)==entry['facets'] and obj['direct_support_formula']==entry['formula'],'Facet/formula mismatch: '+slug)
            obligations=obj['decisive_obligations']
            need(len(obligations)==len(fs),'Decisive obligation count mismatch: '+slug)
            for i,f in enumerate(fs,1):
                need(f['facet_id']==f'F{i}' and f['facet_role']=='REQUIRED','Unexpected facet: '+slug)
                need(obligations[i-1]=={'obligation_id':f'O{i}','type':'FACET','reference':f'F{i}'},'Wrong obligation: '+slug)
            candidates[slug]=entry['sha256']
        need(nfacets==15 and len(candidates['courage_as_multifaceted_quality'])==64,'One-facet Courage/seven two-facet structure not preserved')
        need(candidate['entries'][0]['slug']=='courage_as_multifaceted_quality','Courage candidate order changed')
        facts['eight_exact_candidate_hashes']=candidates
        return '8/8 JSON byte hashes match; Courage F1 only; seven F1 AND F2; provenance and obligations checked without re-running 243 tests'
    test('EIGHT_CANDIDATE_BYTES',candidates_exact)

    def stored_reports():
        nonlocal local,sol
        local=json_obj(repo/STAGE/'reports/results_local.json');sol=json_obj(repo/STAGE/'reports/results_sol.json')
        for side,r in [('Mac',local),('SOL',sol)]:
            need(r.get('validation_status')=='PASS' and r.get('failed_checks')==[],side+' recorded validation not PASS')
            need(r.get('checks_passed')==243 and len(r.get('check_names',[]))==243,side+' stored check identities/count incomplete')
        for key in RESULT_FIELDS:
            need(local.get(key)==sol.get(key),f'Existing Mac/SOL result mismatch on {key}')
        need(local['candidate_sha256']==candidates,'Stored cross-machine candidate map differs from actual files')
        need(local['policy_sha256']==pre['policy_sha256'],'Stored policy pin differs')
        need(local['frozen_contract_sha256']==pre['frozen_contract_shas'],'Stored four-frozen pins differ')
        need(local['owner_signoff_sha256']==candidate['owner_signoff_sha256'],'Stored owner worksheet pin differs')
        need(local['validator_sha256']==digest(repo/STAGE/'validation/build_and_validate_eight_v0_2.py'),
             'Stored validator fingerprint differs from archived code')
        facts['stored_mac_report_sha256']=digest(repo/STAGE/'reports/results_local.json')
        facts['stored_sol_report_sha256']=digest(repo/STAGE/'reports/results_sol.json')
        facts['previous_synthetic_checks']='243/243 PASS stored Mac and SOL; NOT rerun'
        return 'Existing 243-check PASS reports match by exact check names, hashes, identities and failure lists; tests NOT rerun'
    test('STORED_MAC_SOL_RESULTS',stored_reports)

    def gate_integration():
        nonlocal evidence,live
        ep=repo/GATE/'reports/gate_cd_evidence_v03_001.json'
        lp=repo/GATE/'development_runs/courage_p00082_qwen_v03_001.json'
        need(ep.is_file(),f'Missing SOL-exported Gate C/D evidence report on Mac: {ep}')
        need(lp.is_file(),f'Missing SOL-exported fresh Qwen trace on Mac: {lp}')
        evidence=json_obj(ep);live=json_obj(lp)
        need(evidence.get('status')=='PASS_LIVE_POSITIVE_EVIDENCE_INTEGRATION',
             'Stored Gate C/D report is not PASS_LIVE_POSITIVE_EVIDENCE_INTEGRATION')
        need(evidence.get('candidate_count')==8,'Gate C/D report does not cover eight candidate identities')
        need(evidence.get('frozen_policy_sha256')==pre['policy_sha256'],'Gate C/D policy differs')
        need(evidence.get('scope')=='DEVELOPMENT_TECHNICAL_INTEGRATION_NOT_SEMANTIC_ACCURACY','Missing explicit scope limitation')
        pos=evidence.get('fresh_v03_real_model_inference',{})
        need(pos.get('live_positive_supported') is True,'Evidence auditor did not find live positive support')
        need(pos.get('sha256')==digest(lp),'Fresh model trace hash does not match consolidated report')
        need(live.get('status')=='PASS_MODEL_OUTPUT_VALIDATED' and live.get('final',{}).get('label')=='DIRECT_SUPPORT',
             'Fresh live inference did not validate direct support')
        need(live.get('bridge_version')=='v0.3_exact_source_copy_aids','Wrong v0.3 bridge provenance')
        need(live.get('policy_sha256')==pre['policy_sha256'],'Fresh live inference policy pin mismatch')
        need(live.get('candidate_json_sha256')==candidates.get('courage_as_multifaceted_quality'),
             'Fresh live inference did not use exact approved Courage candidate')
        need(live.get('target_passage_id')=='plato_laches_jowett_gutenberg_1584__p00082',
             'Fresh positive test used unexpected passage')
        need(evidence.get('original_strict_rejection',{}).get('flattened_quote_rejected') is True,
             'Original invalid quote rejection not retained')
        need(evidence.get('manual_replay_separate_provenance',{}).get('provenance')=='MANUAL_REPAIR_FIXTURE_NOT_LIVE_MODEL_OUTPUT',
             'Manual evidence is not clearly distinguished from live output')
        need(evidence.get('original_strict_rejection',{}).get('provenance')=='UNMODIFIED_QWEN_OUTPUT_REJECTED',
             'Original strict rejection provenance missing')
        baseline=evidence.get('baseline_real_inference',[])
        need(len(baseline)==2 and {b.get('final',{}).get('label') for b in baseline}=={'CONTEXT_REQUIRED','NO_SUPPORT'},
             'Earlier unresolved/no-support paths not represented')
        ev=live.get('events',[])
        spans=[s for e in ev for s in e.get('verified_evidence',[])]
        need(bool(spans),'Live trace contains no verified exact-source evidence')
        for span in spans:
            need(span.get('passage_id')==live['target_passage_id'],'Evidence from different passage')
            need(isinstance(span.get('quote'),str) and len(span['quote'])>0,'Empty verified quotation')
            a=span.get('start_char');z=span.get('end_char')
            need(type(a) is int and type(z) is int and 0<=a<z,'Invalid code-point offsets')
        need(any(isinstance(row.get('verified_spans'),list) and row['verified_spans'] for row in pos.get('event_replay',[])),
             'Consolidated replay did not re-verify positive spans')
        facts['gate_cd_evidence_sha256']=digest(ep)
        facts['live_v03_model_trace_sha256']=digest(lp)
        facts['positive_live_verified_spans']=len(spans)
        facts['model_integration_limitations']='Development examples only; semantic accuracy not measured; derived char spans not native sentence IDs'
        return f'Existing Gate C/D report PASS; fresh v0.3 unmodified Qwen trace matches report and carries {len(spans)} verified spans; manual replay segregated'
    test('GATE_CD_POSITIVE_INTEGRATION_EVIDENCE',gate_integration)

    def bridge_identity():
        p=repo/GATE/'source_model_bridge_v0_3.py'
        q=repo/GATE/'consolidate_gate_cd_evidence_v0_3.py'
        need(p.is_file() and q.is_file(),'Missing versioned v0.3 bridge/auditor on Mac')
        need(digest(p)=='4a78b80dd84ad39e0c29f9bd3376aefc10405ec7bae91457b17c6e1c336e443f',
             'Source-model bridge differs from audited v0.3 package')
        need(digest(q)=='790ed6fe6976d5527719ff55044c2cc422a97d7c8a5f7294f32a46aed0b29328',
             'Gate C/D consolidator differs from audited v0.3 package')
        # Capture immutable evidence versions, not blind trust that these are unchanged.
        facts['v03_bridge_sha256']=digest(p)
        facts['v03_consolidator_sha256']=digest(q)
        need(evidence is not None and evidence.get('fresh_v03_real_model_inference',{}).get('live_positive_supported') is True,
             'Versioned scripts cannot substitute for a verified live report')
        need(live is not None and live.get('bridge_version')=='v0.3_exact_source_copy_aids',
             'Stored live trace lacks v0.3 bridge version marker')
        return 'v0.3 source-model bridge and consolidation code present; hashes recorded for exact freeze-evidence manifest'
    test('GATE_CD_CODE_PROVENANCE',bridge_identity)

    return summarize(repo,checks,blockers,facts)


def summarize(repo,checks,blockers,facts):
    status='BLOCKED' if blockers else 'READY_TO_FREEZE'
    return {'audit_version':'v0.2','decision':status,'checked_on_utc':dt.datetime.now(dt.timezone.utc).isoformat(),
            'scope':'TECHNICAL_CONTRACT_FREEZE_READINESS_ONLY',
            'checks':checks,'blockers':blockers,'evidence':facts,
            'owner_final_exact_hash_authorization':'NOT_YET_PERFORMED_SEPARATE_POST_READINESS_STEP',
            'freeze_performed':False,
            'limitations':['Does not rerun 243 synthetic checks or prior philosophical reviews.',
                           'Does not assess held-out semantic accuracy, passage-level generalization or philosophical truth.',
                           'A READY_TO_FREEZE decision authorizes preparation of one exact-hash owner signoff; it does not itself freeze any contract.',
                           'Gate D validated development traces and a targeted positive evidence path; not a population-wide accuracy metric.'],
            'next_step':('Resolve only listed blockers; do not alter frozen artifacts' if blockers else
                         'Prepare one consolidated exact-hash owner authorization, then guarded freeze attestations')}


def markdown(r):
    lines=['# P1A — Eight-contract final freeze-readiness assessment v0.2','',
           f'**Decision: `{r["decision"]}`**','',
           f'**Audit generated (UTC):** {r["checked_on_utc"]}','',
           '**Scope:** Technical integrity and integration evidence. No model-accuracy certification, freeze action, or new owner approval.','',
           '## Gate results','', '| Gate | Outcome | Evidence / blocker |','|---|---|---|']
    for x in r['checks']:
        details=str(x['detail']).replace('|','\\|').replace('\n',' ')
        lines.append(f'| `{x["id"]}` | **{x["status"]}** | {details} |')
    lines+=['','## Blocking conditions','']
    if r['blockers']:
        for i,b in enumerate(r['blockers'],1):
            lines.append(f'{i}. **{b["gate"]}:** {b["reason"]}')
    else:
        lines.append('None identified by the checks above. This is a technical readiness decision, not freeze authorization.')
    lines+=['','## Evidence fingerprints','']
    for k,v in r['evidence'].items():
        if isinstance(v,dict):
            lines.append(f'**{k}**')
            for kk,vv in sorted(v.items()):lines.append(f'- `{kk}`: `{vv}`')
            lines.append('')
        else:lines.append(f'- **{k}:** `{v}`')
    lines+=['','## Decision boundary and next action','',
           '- The previously signed definition and facet decisions are preserved without re-review.',
           '- The existing Mac–SOL structural evidence is compared, not recomputed.',
           '- Historical rejected Qwen output and the separately labeled manual repair are not counted as fresh live evidence.',
           '- The v0.3 live evidence establishes one targeted positive path, not theme-wide semantic accuracy.',
           f'- **Next:** {r["next_step"]}.','',
           '**Freeze performed:** NO. **Consolidated owner exact-hash authorization:** not yet collected.','']
    return '\n'.join(lines)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root',type=Path,default=Path('.'))
    ap.add_argument('--tag',required=True,help='Unique tag, e.g. mac_01; files are never overwritten')
    a=ap.parse_args()
    if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,80}',a.tag):
        ap.error('Tag must be an alphanumeric slug up to 81 chars')
    repo=a.repo_root.resolve()
    try:
        report=run(repo)
    except Exception as e:
        report=summarize(repo,[],[{'gate':'AUDIT_INTERNAL','reason':repr(e)}],{})
    path=repo/AUDIT/'reports'
    path.mkdir(parents=True,exist_ok=True)
    p_json=path/f'freeze_readiness_{a.tag}.json'
    p_md=path/f'freeze_readiness_{a.tag}.md'
    if p_json.exists() or p_md.exists():
        print('Refusing to overwrite earlier audit: choose a new --tag',file=sys.stderr)
        return 3
    with p_json.open('x',encoding='utf-8') as f:json.dump(report,f,indent=2,ensure_ascii=False,sort_keys=True);f.write('\n')
    p_md.write_text(markdown(report),encoding='utf-8')
    print('FINAL EIGHT-CONTRACT FREEZE READINESS:',report['decision'])
    for c in report['checks']:
        print(('PASS ' if c['status']=='PASS' else 'BLOCKED ')+c['id']+' — '+c['detail'])
    print('BLOCKERS:',len(report['blockers']))
    print('JSON report:',p_json)
    print('Markdown report:',p_md)
    print('NO FREEZE PERFORMED; NO REVIEW OR SYNTHETIC TESTS RERUN')
    return 0 if report['decision']=='READY_TO_FREEZE' else 2

if __name__=='__main__':sys.exit(main())
