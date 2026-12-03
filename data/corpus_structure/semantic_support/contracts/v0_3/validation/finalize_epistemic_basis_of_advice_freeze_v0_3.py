#!/usr/bin/env python3
"""P1A Epistemic Basis of Advice v0.3: Step 4 freeze gate.

VERIFY (default): no changes, exact hashes/signature/reports checked.
FREEZE (--freeze): evidence snapshot and read-only contract/worksheet/signoff.
Standard library only. Never edits the frozen global policy, rhetoric or wisdom.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # .../contracts/v0_3
REPO = ROOT.parents[3]  # .../VideoAvatar (not needed for mutation)
THEME = ROOT / 'themes' / 'epistemic_basis_of_advice'
REPORTS = ROOT / 'validation' / 'epistemic_basis_of_advice_v0_3'
SIGNOFF = THEME / 'epistemic_basis_of_advice_theme_contract_freeze_signoff_v0_3.md'
EVIDENCE = THEME / 'freeze_evidence_v0_3'
DEFINITION = 'The requirement that sound judgment in matters of education and character must be grounded in personal knowledge, not mere opinion or majority consensus.'
CANDIDATE_ID = 'plato_laches_jowett_gutenberg_1584__theme_batch_001__theme_cand_v04_02'
OWNER = 'Sarthak Pandey'
POLICY_SHA = 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'
PINNED = {
    'policy': ('policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json', POLICY_SHA),
    'rhetoric': ('themes/rhetoric_vs_other_arts_in_function_and_scope/p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json', '16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674'),
    'wisdom': ('themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json', '8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8'),
    'epistemic': ('themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json', '3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286'),
    'validator': ('validation/validate_epistemic_basis_of_advice_v0_3.py', '9d559c2a1cd672a1368cd22f438bde418f469186eea35da450fcad66b29fef0c'),
    'v04': ('validation/epistemic_basis_of_advice_v0_3/source_basis/p1a_theme_candidates_v0.4_smoke.jsonl','45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1'),
    'v05': ('validation/epistemic_basis_of_advice_v0_3/source_basis/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl','c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a'),
}
WORKSHEET = THEME / 'epistemic_basis_of_advice_manual_facet_calibration_v0_1.md'
EXPECTED_TESTS = {
    'global_aggregation': 198, 'global_one_of': 6, 'workflow': 7,
    'epistemic_aggregation': 55, 'epistemic_context': 18,
    'record_positive': 73, 'record_rejections': 43,
}
REPORT_FIELDS = (
    'validation_status','sha256','validator_sha256','check_counts','test_counts',
    'failed_checks','contract_definition','check_names',
)
CHECKLIST = (
    'I confirm the definition above is exact and unchanged from the original v0.4 candidate and v0.5 refined records.',
    'I approve the exact epistemic v0.3 JSON identified by the pinned SHA-256, not the draft.',
    'I accept `PROPOSITION` as the theme type.',
    'I accept F1 (`REQUIRED`): sound judgment about education and character must rest on the adviser’s or judge’s own relevant knowledge.',
    'I accept F2 (`REQUIRED`): mere opinion without adequate knowledge does not suffice for that judgment.',
    'I accept F3 (`REQUIRED`): majority agreement without adequate knowledge does not suffice for that judgment.',
    'I accept `F1 AND F2 AND F3` for `DIRECT_SUPPORT`, with no `ONE_OF` or nondecisive facets.',
    'I accept source-grounded facet-level `CHALLENGED` judgments and their precedence for a `PROPOSITION`, without mistaking missing support for contradiction.',
    'I accept the frozen context gate, exact evidence spans, escalation workflow, and deterministic six-label aggregation without policy changes.',
    'I accept the operational boundaries and exclusions without requiring a particular speaker, keywords, credentials, or blanket rejection of opinions or majorities.',
    'I confirm the manual calibration worksheet accepted the draft and records `20-11-2026` as its review date; that historical date is not altered by this signoff.',
    'I confirm the two Step 3 reports both PASS with 71/71 checks and matching validator/artifact hashes, test counts, check identities, and failures.',
    'I accept `DEVELOPMENT_SET_INFORMED` and recognize this signoff is not held-out or passage-level semantic validation.',
    'I understand this signoff freezes only this epistemic theme contract, and substantive changes require a new version and SHA-256.',
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse_manifest(path: Path, expected_name: str, digest: str):
    require(path.is_file(), f'Missing .sha256 checksum manifest: {path}')
    match = re.fullmatch(r'([0-9a-f]{64})\s+\*?([^\s]+)', path.read_text(encoding='utf-8').strip())
    require(bool(match and match.group(1) == digest and match.group(2) == expected_name),
            f'Checksum manifest mismatch: {path}')


def parse_signoff():
    require(SIGNOFF.is_file(), f'Missing signoff: {SIGNOFF}')
    signed = SIGNOFF.read_text(encoding='utf-8')
    for expected in (DEFINITION, CANDIDATE_ID, PINNED['epistemic'][1], POLICY_SHA,
                     PINNED['rhetoric'][1],PINNED['wisdom'][1]):
        require(expected in signed, 'Signoff missing exact approved source ID/definition/hash: '+expected[:60])
    match = re.search(r'^## Contract-owner checks\s*(.*?)^## Decision\s*', signed, re.M | re.S)
    require(match is not None, 'Missing contract-owner checklist section')
    actual = re.findall(r'^- \[([ xX])\] (.+)$', match.group(1), re.M)
    require(len(actual) == len(CHECKLIST), f'Expected {len(CHECKLIST)} owner checks; found {len(actual)}')
    for i, ((tick, sentence), expected) in enumerate(zip(actual, CHECKLIST), 1):
        require(sentence == expected, f'Checklist statement {i} changed; do not silently modify approval meaning')
        require(tick.lower() == 'x', f'Owner checklist item {i} not approved')
    def field(key):
        m = re.search(r'^\*\*'+re.escape(key)+r':\*\* `([^`]+)`', signed, re.M)
        require(m is not None, f'Cannot locate signoff field: {key}')
        return m.group(1)
    require(field('Freeze decision') == 'APPROVE_AND_FREEZE', 'Freeze decision not APPROVE_AND_FREEZE')
    require(field('Contract owner') == OWNER, 'Contract owner differs from reviewed worksheet')
    require(field('Owner confirmation (type your full name)') == OWNER,
            'Owner confirmation must match exact case-sensitive full name')
    signed_date = field('Freeze-signoff date (YYYY-MM-DD)')
    require(re.fullmatch(r'\d{4}-\d{2}-\d{2}',signed_date) is not None,
            'Freeze-signoff date missing or not YYYY-MM-DD')
    datetime.date.fromisoformat(signed_date)
    print(f'PASS human signoff: {len(CHECKLIST)}/{len(CHECKLIST)} approvals; date {signed_date}')
    return signed_date


def verify():
    for label,(rel,expected_hash) in PINNED.items():
        path = ROOT / rel
        require(path.is_file(),f'Missing pinned {label} input: {path}')
        require(sha(path) == expected_hash,f'SHA-256 mismatch for {label}: {sha(path)}')
        print(f'PASS SHA-256: {label}')
    for label in ('policy','rhetoric','wisdom','epistemic'):
        path=ROOT/PINNED[label][0]
        parse_manifest(path.with_suffix('.sha256'),path.name,PINNED[label][1])
    contract = json.loads((ROOT/PINNED['epistemic'][0]).read_text(encoding='utf-8'))
    require(contract.get('theme_type')=='PROPOSITION','Expected PROPOSITION theme')
    require(contract.get('theme_id')=='epistemic_basis_of_advice','Theme ID mismatch')
    require(contract.get('schema_version')=='v0.3','Schema version mismatch')
    require(contract.get('frozen_definition')==DEFINITION,'Definition altered')
    require(contract.get('global_policy_reference',{}).get('policy_sha256')==POLICY_SHA,
            'Candidate references wrong global policy')
    require(contract.get('source_candidate_reference',{}).get('candidate_id')==CANDIDATE_ID,
            'Original candidate ID altered')
    require(contract.get('source_candidate_reference',{}).get('candidate_file_sha256')==PINNED['v04'][1],
            'Original candidate file pin altered')
    require(contract.get('source_candidate_reference',{}).get('refined_candidate_file_sha256')==PINNED['v05'][1],
            'Refined candidate file pin altered')
    require(contract.get('direct_support_formula')=='F1 AND F2 AND F3', 'Formula altered')
    require(contract.get('alternative_groups')==[], 'ONE_OF unexpectedly introduced')
    require(contract.get('nondecisive_facets')==[], 'Nondecisive facets unexpectedly introduced')
    require([(f['facet_id'],f['facet_role']) for f in contract['facets']]==
            [('F1','REQUIRED'),('F2','REQUIRED'),('F3','REQUIRED')], 'Facet roles or ordering changed')
    require(contract.get('provenance',{}).get('development_exposure')=='DEVELOPMENT_SET_INFORMED',
            'Development provenance altered')
    review = contract.get('review_basis',{})
    require(review.get('worksheet_decision')=='ACCEPT_DRAFT_AS_WRITTEN', 'No accepted human worksheet')
    require(review.get('worksheet_reviewer')==OWNER, 'Worksheet reviewer mismatch')
    require(review.get('worksheet_review_date_as_recorded')=='20-11-2026', 'Original review date changed')
    require(WORKSHEET.is_file(),f'Missing human-reviewed worksheet: {WORKSHEET}')
    ws = WORKSHEET.read_text(encoding='utf-8')
    require('**Current decision:** `ACCEPT_DRAFT_AS_WRITTEN`' in ws, 'Worksheet not accepted')
    require('**Review date (record as actually reviewed):** `20-11-2026`' in ws,
            'Worksheet review date changed')
    require('PENDING HUMAN REVIEW' not in ws, 'Worksheet status still pending human review')
    require(DEFINITION in ws, 'Source definition missing from worksheet')
    require(CANDIDATE_ID in ws, 'Candidate ID missing from worksheet')
    # Reports must pin the *actual* reviewed worksheet bytes, including its user correction.
    local_reports=[]
    checks_expected={'passed':71,'failed':0,'total':71}
    hashes = {k:v for k,v in ((label,sha(ROOT/rel)) for label,(rel,_) in PINNED.items())}
    for tag in ('local','sol'):
        path=REPORTS/f'results_{tag}.json'
        require(path.is_file(), f'Missing Step 3 {tag} report: {path}')
        report=json.loads(path.read_text(encoding='utf-8'))
        require(report.get('validation_status')=='PASS', f'{tag}: Step 3 not PASS')
        require(report.get('validator_sha256')==hashes['validator'],f'{tag}: validator digest mismatch')
        require(report.get('check_counts')==checks_expected,f'{tag}: not 71/71 checks')
        require(report.get('failed_checks')==[],f'{tag}: failures present')
        require(report.get('contract_definition')==DEFINITION,f'{tag}: wrong contract definition')
        require(report.get('test_counts')==EXPECTED_TESTS,f'{tag}: deterministic tests changed')
        reportsha=report.get('sha256')
        require(isinstance(reportsha,dict),f'{tag}: artifact SHA map absent')
        for key in ('policy','rhetoric','wisdom','epistemic','v04','v05'):
            require(reportsha.get(key)==hashes[key],f'{tag}: {key} artifact fingerprint mismatch')
        require(reportsha.get('canonical_v04')==hashes['v04'] and reportsha.get('canonical_v05')==hashes['v05'],
                f'{tag}: original source file hashes mismatch')
        require(reportsha.get('worksheet')==sha(WORKSHEET),f'{tag}: worksheet modified since Step 3')
        names=report.get('check_names')
        checks=report.get('checks')
        require(isinstance(names,list) and len(names)==71 and all(isinstance(n,str) for n in names)
                and len(set(names))==71,f'{tag}: invalid check identity list')
        require(isinstance(checks,list) and len(checks)==71 and
                all(isinstance(x,dict) and x.get('status')=='PASS' for x in checks) and
                [x.get('name') for x in checks]==names,
                f'{tag}: 71 passing check records not aligned with identities')
        local_reports.append((path,report))
    for field in REPORT_FIELDS:
        require(local_reports[0][1].get(field)==local_reports[1][1].get(field),
                f'Cross-machine difference in {field}')
    require(local_reports[0][1]['checks']==local_reports[1][1]['checks'],
            'Cross-machine per-check details differ')
    print('PASS Mac–SOL Step 3: 71/71 each; matching fingerprints, tests, validator and check identities')
    signed_date=parse_signoff()
    return signed_date,local_reports


def freeze(signoff_date,reports):
    require(not EVIDENCE.exists(),f'Freeze evidence already exists; refusing overwrite: {EVIDENCE}')
    # Stage all evidence before publishing final evidence directory.
    staging=Path(tempfile.mkdtemp(prefix='.epistemic_freeze_staging_',dir=THEME))
    try:
        snapshot_paths=[]
        for report_path,_ in reports:
            snapshot=staging/report_path.name
            shutil.copy2(report_path,snapshot)
            snapshot_paths.append(snapshot)
        for tag in ('local','sol'):
            p=REPORTS/f'report_{tag}.md'
            if p.is_file():
                shutil.copy2(p,staging/p.name)
                snapshot_paths.append(staging/p.name)
        att={
            'artifact':'P1A v0.5.3 Epistemic Basis of Advice theme-facet contract',
            'schema_version':'v0.3',
            'freeze_status':'HUMAN_APPROVED_FROZEN',
            'freeze_signoff_date':signoff_date,
            'contract_owner':OWNER,
            'candidate_id':CANDIDATE_ID,
            'definition':DEFINITION,
            'frozen_contract_sha256':PINNED['epistemic'][1],
            'global_policy_sha256':POLICY_SHA,
            'prior_rhetoric_sha256':PINNED['rhetoric'][1],
            'prior_wisdom_sha256':PINNED['wisdom'][1],
            'source_candidate_sha256':{'v0.4':PINNED['v04'][1], 'v0.5':PINNED['v05'][1]},
            'reviewed_worksheet_sha256':sha(WORKSHEET),
            'step3_validator_sha256':PINNED['validator'][1],
            'step4_finalizer_sha256':sha(Path(__file__)),
            'signoff_sha256':sha(SIGNOFF),
            'step3_report_sha256':{path.name:sha(path) for path,_ in reports},
            'step3_check_counts_per_environment':{'passed':71,'total':71,'failed':0},
            'step3_test_counts':EXPECTED_TESTS,
            'cross_machine_report_comparison':'PASS',
            'provenance':'DEVELOPMENT_SET_INFORMED',
            'limitations':'Deterministic, synthetic, structural, literal evidence-integrity checks; no held-out evaluation or proof of LLM semantic judgment accuracy',
        }
        attfile=staging/'epistemic_basis_of_advice_freeze_attestation_v0_3.json'
        attfile.write_text(json.dumps(att,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
        snapshot_paths.append(attfile)
        for path in snapshot_paths:
            path.chmod(path.stat().st_mode & ~0o222)
        staging.rename(EVIDENCE)
    finally:
        if staging.exists():
            shutil.rmtree(staging)
    for path in (ROOT/PINNED['epistemic'][0],(ROOT/PINNED['epistemic'][0]).with_suffix('.sha256'),
                 WORKSHEET,SIGNOFF):
        path.chmod(path.stat().st_mode & ~0o222)
    print('FROZEN: epistemic contract, checksum, reviewed worksheet, signoff and freeze evidence read-only')
    print('Attestation:',EVIDENCE/'epistemic_basis_of_advice_freeze_attestation_v0_3.json')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--freeze',action='store_true',help='After signed approval and both Step 3 reports PASS, freeze the exact v0.3 candidate')
    args=parser.parse_args()
    try:
        date,reports=verify()
        if args.freeze:
            freeze(date,reports)
        else:
            print('VERIFIED: Ready to freeze; nothing changed. Use --freeze only after reviewing owner signoff.')
        return 0
    except (OSError,ValueError,KeyError,TypeError) as exc:
        print('FAIL:',exc,file=sys.stderr)
        return 1

if __name__=='__main__':
    sys.exit(main())
