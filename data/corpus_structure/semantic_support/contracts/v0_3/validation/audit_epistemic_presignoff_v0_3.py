#!/usr/bin/env python3
"""Read-only technical presignoff audit for P1A Epistemic Basis of Advice v0.3.

Run from any working directory:
  python3 data/corpus_structure/semantic_support/contracts/v0_3/validation/audit_epistemic_presignoff_v0_3.py

This NEVER approves a signoff, changes checked boxes, hashes files, or freezes anything.
It verifies technical evidence before the actual contract owner signs.
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[4]
THEME = ROOT / 'themes/epistemic_basis_of_advice'
REPORTS = ROOT / 'validation/epistemic_basis_of_advice_v0_3'
DEFINITION = ('The requirement that sound judgment in matters of education and character must '
              'be grounded in personal knowledge, not mere opinion or majority consensus.')
CANDIDATE_ID = 'plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_02'
PINNED = {
 'policy':('policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json', 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'),
 'rhetoric':('themes/rhetoric_vs_other_arts_in_function_and_scope/p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json', '16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674'),
 'wisdom':('themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json', '8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8'),
 'epistemic':('themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json', '3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286'),
 'validator':('validation/validate_epistemic_basis_of_advice_v0_3.py','9d559c2a1cd672a1368cd22f438bde418f469186eea35da450fcad66b29fef0c'),
 'v04':('validation/epistemic_basis_of_advice_v0_3/source_basis/p1a_theme_candidates_v0.4_smoke.jsonl','45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1'),
 'v05':('validation/epistemic_basis_of_advice_v0_3/source_basis/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl','c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a'),
}
EXPECTED_TESTS = {'global_aggregation':198,'global_one_of':6,'workflow':7,
                  'epistemic_aggregation':55,'epistemic_context':18,'record_positive':73,'record_rejections':43}
REPORT_FIELDS = ('validation_status','sha256','validator_sha256','check_counts','test_counts',
                 'failed_checks','contract_definition','check_names','checks')
failures = []
checks_run = 0

def check(title, condition, detail=''):
 global checks_run
 checks_run += 1
 print(('PASS' if condition else 'FAIL')+' | '+title+(' | '+detail if detail else ''))
 if not condition: failures.append(title)

def sha(path):
 return hashlib.sha256(path.read_bytes()).hexdigest()

def load_json(path):
 return json.loads(path.read_text(encoding='utf-8'))

def candidate(path):
 matches=[json.loads(s) for s in path.read_text(encoding='utf-8').splitlines() if s.strip()]
 return [r for r in matches if r.get('candidate_id')==CANDIDATE_ID]

def main():
 try:
  print('READ-ONLY TECHNICAL AUDIT — no approval, mutation, or freeze')
  print('Repository:', REPO)
  h={}
  for key,(relative,expected) in PINNED.items():
   path=ROOT/relative
   good=path.is_file()
   check(f'File present: {key}', good)
   if not good: continue
   h[key]=sha(path)
   check(f'Pinned SHA-256: {key}', h[key]==expected)
   if key in ('policy','rhetoric','wisdom','epistemic'):
    mf=path.with_suffix('.sha256')
    valid=mf.is_file() and mf.read_text(encoding='utf-8').strip().split()[0]==expected
    check(f'Checksum manifest: {key}', valid)
  if any(k not in h for k in PINNED):
   print('BLOCKED: missing inputs prevent independent verification')
   return 1
  for key,filename in (('v04','p1a_theme_candidates_v0.4_smoke.jsonl'),
                       ('v05','p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl')):
   path=REPO/'data/corpus_structure/themes/candidates'/filename
   present=path.is_file()
   check(f'Canonical candidate file: {key}',present)
   if present:check(f'Canonical candidate equals pinned snapshot: {key}',sha(path)==h[key])
  c=load_json(ROOT/PINNED['epistemic'][0])
  p=load_json(ROOT/PINNED['policy'][0])
  for key in ('v04','v05'):
   matches=candidate(ROOT/PINNED[key][0])
   check(f'Original candidate ID unique: {key}',len(matches)==1)
   if len(matches)==1:
    r=matches[0]
    check(f'Exact source definition: {key}',r.get('candidate_definition')==DEFINITION==c.get('frozen_definition'))
    check(f'Candidate identity and provenance: {key}',
          r.get('work')=='Laches' and r.get('source_id')=='plato_laches_jowett_gutenberg_1584' and
          r.get('review_status')=='UNREVIEWED' and r.get('structural_validation')=='STRUCTURALLY_VALID')
  check('Theme type and identity',c.get('theme_type')=='PROPOSITION' and c.get('theme_id')=='epistemic_basis_of_advice')
  check('Candidate points to frozen policy',
        c.get('global_policy_reference',{}).get('policy_sha256')==h['policy'] and
        c.get('global_policy_reference',{}).get('policy_version')=='v0.3')
  src=c.get('source_candidate_reference',{})
  check('Candidate references and source pins',src.get('candidate_id')==CANDIDATE_ID and
        src.get('candidate_file_sha256')==h['v04'] and src.get('refined_candidate_file_sha256')==h['v05'])
  fs=c.get('facets',[])
  check('F1/F2/F3 all REQUIRED',[(f.get('facet_id'),f.get('facet_role')) for f in fs]==
        [('F1','REQUIRED'),('F2','REQUIRED'),('F3','REQUIRED')])
  check('Strict conjunctive support, no alternatives',
        c.get('direct_support_formula')=='F1 AND F2 AND F3' and
        c.get('alternative_groups')==[] and c.get('nondecisive_facets')==[] and
        [o.get('reference') for o in c.get('decisive_obligations',[])]==['F1','F2','F3'])
  check('Accepted facet operational boundaries present',len(fs)==3 and
        all(f.get('facet_text') and f.get('review_note') for f in fs))
  scope=' '.join(c.get('scope_notes',[])).lower()
  exclusions=' '.join(c.get('exclusion_notes',[])).lower()
  check('Epistemic overclaim exclusions present',len(c.get('exclusion_notes',[]))>=6 and
        'credential' in exclusions and 'majority' in exclusions and 'opinion' in exclusions and
        'speaker' in exclusions)
  check('PROPOSITION challenge and context explicitly retained',
        'challenges' in scope and 'context' in scope and 'source' in scope)
  check('Frozen PROPOSITION supports challenges',
        p.get('theme_types',{}).get('PROPOSITION',{}).get('facet_relations')==
        ['SUPPORTED','CHALLENGED','NOT_ESTABLISHED'] and
        p.get('challenge_policy',{}).get('PROPOSITION',{}).get('facet_level_CHALLENGED_allowed') is True)
  check('Context levels and six reason codes preserved',
        p.get('context_policy',{}).get('levels')==['C0','C1','C2'] and
        len(p.get('context_policy',{}).get('reason_codes',[]))==6)
  ep=p.get('evidence_policy',{})
  check('Exact literal evidence spans required for SUPPORTED and CHALLENGED',
        ep.get('authorized_context_only') is True and
        ep.get('SUPPORTED',{}).get('evidence_span')=='REQUIRED_EXACT_LITERAL_SUBSTRING' and
        ep.get('CHALLENGED',{}).get('evidence_span')=='REQUIRED_EXACT_LITERAL_SUBSTRING' and
        ep.get('NOT_ESTABLISHED',{}).get('evidence_span') is None)
  agg=p.get('deterministic_aggregation',{})
  check('Frozen six-way deterministic label precedence',
        agg.get('precedence')==['CONTEXT_REQUIRED','CHALLENGES','DIRECT_SUPPORT',
                                'QUALIFIED_SUPPORT','RELATED_ONLY','NO_SUPPORT'] and
        agg.get('final_label_source')=='DETERMINISTIC_CODE_ONLY' and
        agg.get('llm_may_not_override_final_label') is True)
  check('Frozen context workflow unchanged',
        p.get('workflow_policy',{}).get('states')==
        ['RESOLVED','CONTEXT_ESCALATION_REQUIRED','HUMAN_REVIEW'])
  check('No held-out provenance misrepresentation',
        c.get('provenance',{}).get('development_exposure')=='DEVELOPMENT_SET_INFORMED' and
        c.get('provenance',{}).get('eligible_as_held_out_validation_evidence') is False)
  ws=THEME/'epistemic_basis_of_advice_manual_facet_calibration_v0_1.md'
  check('Reviewed worksheet present',ws.is_file())
  if ws.is_file():
   wstext=ws.read_text(encoding='utf-8')
   check('Worksheet accepted and no longer pending',
         '**Current decision:** `ACCEPT_DRAFT_AS_WRITTEN`' in wstext and
         'PENDING HUMAN REVIEW' not in wstext)
   check('Worksheet original review date retained',
         '**Review date (record as actually reviewed):** `20-11-2026`' in wstext)
   check('Worksheet exact definition retained',DEFINITION in wstext)
  loaded=[]
  for tag in ('local','sol'):
   report=REPORTS/f'results_{tag}.json'
   check(f'Actual Step 3 JSON report present: {tag}',report.is_file())
   if not report.is_file():continue
   try: r=load_json(report)
   except Exception as e:
    check(f'Step 3 JSON parse: {tag}',False,str(e));continue
   loaded.append((tag,r))
   check(f'Step 3 status and 71/71 checks: {tag}',
         r.get('validation_status')=='PASS' and
         r.get('check_counts')=={'passed':71,'failed':0,'total':71} and
         r.get('failed_checks')==[])
   check(f'Step 3 validator SHA and deterministic counts: {tag}',
         r.get('validator_sha256')==h['validator'] and
         r.get('test_counts')==EXPECTED_TESTS)
   hmap=r.get('sha256',{})
   check(f'Step 3 exact artifact SHA map: {tag}',isinstance(hmap,dict) and
         all(hmap.get(k)==h[k] for k in PINNED if k!='validator') and
         hmap.get('canonical_v04')==h['v04'] and hmap.get('canonical_v05')==h['v05'] and
         ws.is_file() and hmap.get('worksheet')==sha(ws))
   items=r.get('checks',[])
   names=r.get('check_names',[])
   check(f'Step 3 individual PASS records and check identities: {tag}',
         isinstance(items,list) and len(items)==71 and
         isinstance(names,list) and len(names)==71 and
         len(set(names))==71 and all(isinstance(x,dict) and x.get('status')=='PASS' for x in items) and
         [x.get('name') for x in items]==names and
         r.get('contract_definition')==DEFINITION)
  if len(loaded)==2:
   l,s=(x[1] for x in loaded)
   check('Actual Mac/SOL report fields identical',all(l.get(f)==s.get(f) for f in REPORT_FIELDS))
  else:check('Actual Mac/SOL report pair available',False)
  print('\nTECHNICAL AUDIT:', 'PASS' if not failures else 'FAIL')
  print(f'{checks_run-len(failures)}/{checks_run} technical checks passed')
  print('OWNER SIGNOFF: NOT PERFORMED BY THIS SCRIPT')
  if failures:
   print('Unresolved technical checks:', '; '.join(failures))
  else:
   print('Technical owner-note issues #1, #2, #9, #10, #12 verified against repo inputs.')
   print('Owner must personally decide #13–#14 and approve the exact contract; do not infer consent.')
  return 0 if not failures else 1
 except Exception as e:
  print('AUDIT ABORTED:',type(e).__name__,str(e),file=sys.stderr)
  return 2

if __name__=='__main__':sys.exit(main())
