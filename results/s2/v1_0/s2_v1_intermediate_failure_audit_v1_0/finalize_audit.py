#!/usr/bin/env python3
"""Explicit owner authorization; does not edit scores or selection artifacts."""
import argparse, hashlib, json, datetime
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--experiment-dir',type=Path,required=True);p.add_argument('--approve-sha256',required=True);a=p.parse_args()
here=Path(__file__).resolve().parent; d=here/'serious_error_audit_PROPOSED.json'; h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
if h(d)!=a.approve_sha256:raise RuntimeError('Approval digest mismatch')
x=json.loads(d.read_text()); e=a.experiment_dir
if x['status']!='PROPOSED_SERIOUS_ERROR_AUDIT_PENDING_OWNER_APPROVAL':raise RuntimeError('Unexpected draft status')
for key,path in [('score_freeze_sha256',e/'local_frozen_scores/score_freeze.json'),('result_sha256',e/'local_development_run/result.json'),('selection_sha256',e/'local_selection/selection.json'),('serious_flag_audit_sha256',here/'serious_flag_audit.jsonl')]:
    if h(path)!=x[key]:raise RuntimeError(f'Hash mismatch: {path}')
print('Read FAILURE_ANALYSIS.md and serious_flag_audit.jsonl before approving. Both epochs have material regressions. This closes the original intermediate selection audit, not training authorization.')
if input('Type APPROVE AUDIT to record project-owner approval: ')!='APPROVE AUDIT':raise SystemExit('Not approved; no files changed')
x['status']='PROJECT_OWNER_APPROVED_SERIOUS_ERROR_AUDIT';x['approved_draft_sha256']=a.approve_sha256;x['approval_method']='Explicit project-owner terminal confirmation';x['approved_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
with (here/'serious_error_audit_APPROVED.json').open('x') as f:json.dump(x,f,indent=2,sort_keys=True,ensure_ascii=False);f.write('\n')
print('Approved audit recorded; run the original selector with --audit and a fresh output directory.')
