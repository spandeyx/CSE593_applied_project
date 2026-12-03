#!/usr/bin/env python3
"""Step 4 wisdom v0.3 freeze gate. Standard library only.

Verifies owner signoff, immutable artifact SHA-256 pins and both Step 3
reports. --freeze snapshots evidence and sets approved files read-only.
Does not edit contract JSON, global policy, or rhetoric contract.
"""
from __future__ import annotations
import argparse
import datetime
import hashlib
import json
import re
import shutil
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # contracts/v0_3
THEME = ROOT / 'themes' / 'the_nature_of_human_wisdom'
VAL = ROOT / 'validation' / 'human_wisdom_v0_3'
PINS = {
 'policy': ('policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json', 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'),
 'rhetoric': ('themes/rhetoric_vs_other_arts_in_function_and_scope/p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json', '16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674'),
 'wisdom': ('themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json', '8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8'),
 'worksheet': ('themes/the_nature_of_human_wisdom/the_nature_of_human_wisdom_manual_facet_calibration_v0_1_reviewed.md', '75c118274f2a266ab9c892a17efd24b3eec7ad7c526b5f6bb37d59d0e099996e'),
 'step3_validator': ('validation/validate_human_wisdom_v0_3.py', '7706670dd0113e1595bf6997c81ef7bf7cf393057129baed8a3ad7a81a03ee34'),
}
EXPECTED_TEST_COUNTS = {'global_aggregation':198,'global_one_of':6,'workflow':7,'wisdom_aggregation':9,'wisdom_context':18,'record_positive':27,'record_rejections':22}
DEFINITION = 'A philosophical inquiry into whether human beings can possess true wisdom, and what it means to know that one knows nothing'
SIGNOFF = THEME / 'wisdom_theme_contract_freeze_signoff_v0_3.md'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def die(message):raise ValueError(message)
def check(condition,message):
 if not condition:die(message)

def validate():
 for label,(rel,expected) in PINS.items():
  path=ROOT/rel
  check(path.is_file(),f'Missing {label}: {path}')
  actual=sha(path)
  check(actual==expected,f'{label} SHA-256 mismatch: {actual}')
  print('PASS SHA-256:',label)
 for label in ('policy','rhetoric','wisdom'):
  path=ROOT/PINS[label][0]
  manifest=path.with_suffix('.sha256')
  check(manifest.is_file(),f'Missing {label} .sha256 manifest')
  check(manifest.read_text().strip().split()[0]==PINS[label][1],f'{label} .sha256 manifest mismatch')
 wisdom=json.loads((ROOT/PINS['wisdom'][0]).read_text())
 check(wisdom.get('frozen_definition')==DEFINITION,'Definition changed')
 check(wisdom.get('theme_type')=='INQUIRY','Theme type changed')
 check(wisdom.get('direct_support_formula')=='F1 AND F2','Formula changed')
 check(wisdom.get('alternative_groups')==[],'Alternatives changed')
 check(wisdom.get('global_policy_reference',{}).get('policy_sha256')==PINS['policy'][1],'Referenced policy mismatch')
 check(wisdom.get('review_basis',{}).get('worksheet_review_date_as_recorded')=='19-10-2026','Review date unexpectedly changed')
 check(wisdom.get('provenance',{}).get('development_exposure')=='DEVELOPMENT_SET_INFORMED','Provenance mismatch')
 check(SIGNOFF.is_file(),'Missing human signoff')
 signed=SIGNOFF.read_text(encoding='utf-8')
 check(DEFINITION in signed,'Signoff missing exact definition')
 check(PINS['wisdom'][1] in signed and PINS['policy'][1] in signed,'Signoff lacks pinned hashes')
 m=re.search(r'## Contract-owner checks\s*(.*?)\s*## Decision',signed,re.S)
 check(m is not None,'Cannot find contract-owner checklist')
 checks=re.findall(r'^- \[([ xX])\] ',m.group(1),re.M)
 check(len(checks)==11,'Expected 11 owner checks')
 check(all(x.lower()=='x' for x in checks),'Owner checklist not fully checked')
 def value(key):
  match=re.search(r'^\*\*'+re.escape(key)+r':\*\* `([^`]+)`',signed,re.M)
  return match.group(1) if match else None
 check(value('Freeze decision')=='APPROVE_AND_FREEZE','Freeze decision must be APPROVE_AND_FREEZE')
 check(value('Contract owner')=='Sarthak Pandey','Contract owner mismatch')
 check(value('Owner confirmation (type your full name)')=='Sarthak Pandey','Owner confirmation not completed')
 date=value('Freeze-signoff date (YYYY-MM-DD)')
 check(date is not None and re.fullmatch(r'\d{4}-\d{2}-\d{2}',date),'Missing/invalid freeze-signoff date')
 datetime.date.fromisoformat(date)
 print('PASS signoff: 11/11 checks; exact-hash owner approval; signoff date',date)
 reports=[]
 for tag in ('local','sol'):
  path=VAL/f'results_{tag}.json'
  check(path.is_file(),f'Missing {tag} report: {path}')
  obj=json.loads(path.read_text())
  check(obj.get('validation_status')=='PASS',f'{tag} report does not PASS')
  check(obj.get('check_counts')=={'passed':46,'failed':0,'total':46},f'{tag} check counts invalid')
  check(obj.get('failed_checks')==[],f'{tag} has failed checks')
  check(obj.get('contract_definition')==DEFINITION,f'{tag} definition mismatch')
  check(all(obj.get('sha256',{}).get(k)==PINS[k][1] for k in ('policy','rhetoric','wisdom','worksheet')),f'{tag} artifact fingerprints disagree')
  check(all(obj.get('test_counts',{}).get(k)==v for k,v in EXPECTED_TEST_COUNTS.items()),f'{tag} deterministic test counts changed')
  reports.append((path,obj))
 for field in ('validation_status','sha256','check_counts','test_counts','failed_checks','contract_definition'):
  check(reports[0][1][field]==reports[1][1][field],f'Cross-machine {field} mismatch')
 print('PASS Mac–SOL reports: 46/46; identical fingerprints, tests, checks and failures')
 return date,reports

def freeze(date,reports):
 evidence=THEME/'freeze_evidence_v0_3'
 if evidence.exists(): die('Freeze-evidence folder already exists; do not silently overwrite prior freeze')
 evidence.mkdir()
 for path,_ in reports:
  shutil.copy2(path,evidence/path.name)
 for tag in ('local','sol'):
  src=VAL/f'report_{tag}.md'
  if src.is_file():shutil.copy2(src,evidence/src.name)
 attestation={
  'artifact':'P1A v0.5.3 human wisdom theme-facet contract',
  'version':'v0.3',
  'freeze_status':'HUMAN_APPROVED_FROZEN',
  'freeze_signoff_date':date,
  'contract_owner':'Sarthak Pandey',
  'contract_sha256':PINS['wisdom'][1],
  'policy_sha256':PINS['policy'][1],
  'rhetoric_sha256':PINS['rhetoric'][1],
  'reviewed_worksheet_sha256':PINS['worksheet'][1],
  'validator_sha256':PINS['step3_validator'][1],
  'signoff_sha256':sha(SIGNOFF),
  'step3_reports_sha256':{path.name:sha(path) for path,_ in reports},
  'step3_structural_checks_per_machine':46,
  'cross_machine_result':'PASS',
  'provenance':'DEVELOPMENT_SET_INFORMED',
  'scope_limit':'Synthetic structural and deterministic policy testing; no passage/LLM correctness or held-out evaluation claim',
 }
 att=evidence/'wisdom_freeze_attestation_v0_3.json'
 att.write_text(json.dumps(attestation,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
 # Only freeze theme-specific approved records; policy/rhetoric files remain untouched.
 readonly=[ROOT/PINS['wisdom'][0],(ROOT/PINS['wisdom'][0]).with_suffix('.sha256'),SIGNOFF,ROOT/PINS['worksheet'][0]]
 readonly.extend(evidence.iterdir())
 for path in readonly:
  path.chmod(path.stat().st_mode & ~0o222)
 print('FROZEN: wisdom contract, manifest, worksheet, signoff and evidence snapshots read-only')
 print('Attestation:',att)

def main():
 ap=argparse.ArgumentParser(description=__doc__)
 ap.add_argument('--freeze',action='store_true',help='after exact-hash signoff and both reports PASS, snapshot evidence and set files read-only')
 args=ap.parse_args()
 try:
  date,reports=validate()
  if args.freeze:freeze(date,reports)
  else:print('VERIFIED: Ready to freeze; no files changed. Use --freeze after owner approval.')
 except Exception as exc:
  print('FAIL:',exc,file=sys.stderr)
  return 1
 return 0

if __name__=='__main__':sys.exit(main())
