#!/usr/bin/env python3
"""Justice and Piety v0.3 Step 4 freeze gate.

Default: READ ONLY verification. --freeze: verify again, snapshot audit evidence,
and make ONLY this theme's approved files and evidence read-only.
Does not edit the global policy, earlier frozen themes, v0.4/v0.5 candidates,
or the Step 3 validator. This checks deterministic structural reproducibility,
not philosophical truth, empirical LLM accuracy, or held-out generalization.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]  # .../contracts/v0_3
THEME = BASE / 'themes' / 'the_relationship_between_justice_and_piety'
REPORTS = BASE / 'validation' / 'the_relationship_between_justice_and_piety_v0_3'
CONTRACT_NAME = 'p1a_v0_5_3_theme_facet_contract_the_relationship_between_justice_and_piety_v0_3.json'
WORKSHEET_NAME = 'the_relationship_between_justice_and_piety_manual_facet_calibration_v0_1.md'
SIGNOFF_NAME = 'the_relationship_between_justice_and_piety_theme_contract_freeze_signoff_v0_3.md'
CONTRACT = THEME / CONTRACT_NAME
WORKSHEET = THEME / WORKSHEET_NAME
SIGNOFF = THEME / SIGNOFF_NAME
EVIDENCE = THEME / 'freeze_evidence_v0_3'
OWNER = 'Sarthak Pandey'
DEFINITION = ('The question of whether piety is a subset of justice or a distinct moral domain, '
              'and whether actions that are just may or may not be pious.')
CANDIDATE_ID = 'plato_euthyphro_jowett_gutenberg_1642__theme_batch_001__theme_cand_v04_02'
PINS = {
    'policy': ('policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json',
               'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'),
    'rhetoric': ('themes/rhetoric_vs_other_arts_in_function_and_scope/p1a_v0_5_3_theme_facet_contract_rhetoric_vs_other_arts_in_function_and_scope_v0_3.json',
                 '16e4901cf72ccf225f8d5f252c638828af9a69847a7c450e2d1669b888b3c674'),
    'wisdom': ('themes/the_nature_of_human_wisdom/p1a_v0_5_3_theme_facet_contract_the_nature_of_human_wisdom_v0_3.json',
               '8b1611fe7a567c036de29055959a6d9d4838ec974141b4fd70e6a75d37f248e8'),
    'epistemic': ('themes/epistemic_basis_of_advice/p1a_v0_5_3_theme_facet_contract_epistemic_basis_of_advice_v0_3.json',
                  '3282202cc4f7dd6761b1cbad43095a95bd06784871acf7bc08d94613497ec286'),
    'justice_piety': ('themes/the_relationship_between_justice_and_piety/' + CONTRACT_NAME,
                       '4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473'),
    'worksheet': ('themes/the_relationship_between_justice_and_piety/' + WORKSHEET_NAME,
                   '22dfedddffb7470f6da357298114b8f4743446afa8da0b6ddda5a7b2edec1ba4'),
    'validator': ('validation/validate_the_relationship_between_justice_and_piety_v0_3.py',
                   'c673fb9732ff4ded51bbf31ef6534c1b32e71b52c1b650d30d46d87df4b72bff'),
    'v04': ('validation/the_relationship_between_justice_and_piety_v0_3/source_basis/p1a_theme_candidates_v0.4_smoke.jsonl',
            '45ab204dd82f12b14dfd60ceb02f2239aa361e864d1b3fcceccb5350d7a0bed1'),
    'v05': ('validation/the_relationship_between_justice_and_piety_v0_3/source_basis/p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl',
            'c61fbbf45c91b20e8c567f16ccd66f66c21c3407a82f0d7ddee84b752bcad22a'),
}
EXPECTED_TESTS = {
    'global_aggregation': 198,
    'global_one_of': 6,
    'workflow': 7,
    'inquiry_aggregation': 9,
    'inquiry_context': 18,
    'record_positive': 27,
    'record_rejections': 41,
}
EXPECTED_CHECK_COUNTS = {'passed': 83, 'failed': 0, 'total': 83}
REPORT_COMPARE_FIELDS = (
    'validation_status', 'sha256', 'validator_sha256', 'check_counts',
    'test_counts', 'failed_checks', 'contract_definition', 'check_names',
)
CHECKLIST = (
    'I verify the definition above matches the original v0.4 and v0.5 candidate records exactly, without replacing either historical source record.',
    'I approve only the exact Justice and Piety v0.3 JSON identified by SHA-256 `4bd147fcc69c8046eed6ab6c3e22f7e65bfb0c1c59b6b95b7381879dbc4aa473`, not the draft.',
    'I accept `INQUIRY` as the correct theme type; it does not mandate a preferred answer to either question.',
    'I accept F1 (`REQUIRED`): the inquiry examines whether piety belongs within justice or represents a distinct moral domain.',
    'I accept F2 (`REQUIRED`): the inquiry examines whether just actions must also be pious, preserving the just-action-to-piety direction.',
    'I accept `F1 AND F2` for `DIRECT_SUPPORT`; neither facet may substitute for the other.',
    'I accept no `ONE_OF` or nondecisive facet groups: the original answer alternatives do not constitute interchangeable evidence obligations.',
    'I accept that `INQUIRY` facets permit `SUPPORTED` and `NOT_ESTABLISHED`, but not facet-level `CHALLENGED`.',
    'I accept `CHALLENGES` only for an exact-span-grounded explicit theme-level challenge to necessary inquiry framing, not disagreement with a proposed answer.',
    'I accept the frozen exact-evidence, context gate, reason codes, C0/C1/C2 escalation, workflow, and deterministic six-label precedence without changing global policy v0.3.',
    'I accept the eight approved exclusions and the distinction between pious-to-just and just-to-pious implications without introducing extra doctrine.',
    'I confirm the human-accepted calibration worksheet records `ACCEPT_DRAFT_AS_WRITTEN` on `2026-11-21`; this does not itself authorize freezing.',
    'I acknowledge Step 3 Mac and SOL must both PASS with 83/83 checks, the same validator and artifact hashes, identical test counts, check names, and failures, as independently enforced by the finalizer.',
    'I accept `DEVELOPMENT_SET_INFORMED`, acknowledge these tests are not held-out or passage-level semantic evaluation, and authorize freezing only this v0.3 Justice and Piety contract; substantive changes need a new version and hash.',
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_checksum(path, expected_filename, expected_sha):
    require(path.is_file(), 'Required checksum manifest missing: {}'.format(path))
    m = re.fullmatch(r'([0-9a-f]{64})\s+\*?([^\s]+)',
                     path.read_text(encoding='utf-8').strip())
    require(bool(m and m.group(1) == expected_sha and m.group(2) == expected_filename),
            'Checksum manifest incorrect: {}'.format(path))


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def unique_candidate(path):
    rows = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines()
            if line.strip()]
    matches = [r for r in rows if r.get('candidate_id') == CANDIDATE_ID]
    require(len(matches) == 1,
            'Missing or duplicate source candidate {} in {}'.format(CANDIDATE_ID, path))
    return matches[0]


def verify_files():
    files = {}
    for label, (rel, expected) in PINS.items():
        p = BASE / rel
        require(p.is_file(), 'Missing pinned artifact {}: {}'.format(label, p))
        found = sha(p)
        require(found == expected,
                'SHA-256 mismatch {}: expected {} found {}'.format(label, expected, found))
        files[label] = p
        print('PASS SHA-256:', label)

    for label in ('policy', 'rhetoric', 'wisdom', 'epistemic', 'justice_piety'):
        p = files[label]
        parse_checksum(p.with_suffix('.sha256'), p.name, PINS[label][1])

    contract = read_json(CONTRACT)
    require(contract.get('schema_version') == 'v0.3' and
            contract.get('schema_name') == 'P1A_Evidence_v0.5.3_ThemeFacetContract' and
            contract.get('theme_id') == 'the_relationship_between_justice_and_piety' and
            contract.get('theme_type') == 'INQUIRY', 'Contract schema/version/type mismatch')
    require(contract.get('frozen_definition') == DEFINITION, 'Contract definition changed')
    ref = contract.get('global_policy_reference') or {}
    require(ref.get('policy_sha256') == PINS['policy'][1] and
            ref.get('policy_version') == 'v0.3', 'Wrong frozen policy reference')
    src = contract.get('source_candidate_reference') or {}
    require(src.get('candidate_id') == CANDIDATE_ID and
            src.get('candidate_file_sha256') == PINS['v04'][1] and
            src.get('refined_candidate_file_sha256') == PINS['v05'][1],
            'Candidate/source file reference changed')
    require(contract.get('direct_support_formula') == 'F1 AND F2' and
            contract.get('alternative_groups') == [] and
            contract.get('nondecisive_facets') == [], 'Approved formula/alternatives changed')
    facets = contract.get('facets')
    require(isinstance(facets, list) and len(facets) == 2 and
            [(f.get('facet_id'), f.get('facet_role')) for f in facets] ==
            [('F1', 'REQUIRED'), ('F2', 'REQUIRED')], 'Facets/roles changed')
    require(facets[0].get('decision_scope') == 'DOMAIN_RELATION_PIETY_AND_JUSTICE' and
            facets[1].get('decision_scope') == 'JUST_ACTION_TO_PIETY_RELATION',
            'Facet directions/scopes changed')
    review = contract.get('review_basis') or {}
    require(review.get('worksheet_decision') == 'ACCEPT_DRAFT_AS_WRITTEN' and
            review.get('worksheet_review_date_as_recorded') == '2026-11-21' and
            review.get('worksheet_reviewer') == OWNER, 'Review metadata changed')
    require(contract.get('provenance', {}).get('development_exposure') ==
            'DEVELOPMENT_SET_INFORMED', 'False held-out provenance')
    ws = WORKSHEET.read_text(encoding='utf-8')
    require('**Human-owner decision:** `ACCEPT_DRAFT_AS_WRITTEN`' in ws and
            '**Review date (owner confirmation):** `2026-11-21`' in ws and
            DEFINITION in ws and CANDIDATE_ID in ws, 'Human-accepted worksheet incomplete')
    require('does not freeze' in ws.lower() or 'not freeze authorization' in ws.lower(),
            'Worksheet incorrectly conflates calibration and freeze authorization')

    source = [unique_candidate(files['v04']), unique_candidate(files['v05'])]
    for row in source:
        require(row.get('candidate_definition') == DEFINITION and
                row.get('candidate_theme_label') == 'the relationship between justice and piety' and
                row.get('source_id') == 'plato_euthyphro_jowett_gutenberg_1642' and
                row.get('review_status') == 'UNREVIEWED',
                'Source record does not match original definition/provenance')
    for label in ('rhetoric', 'wisdom', 'epistemic'):
        prior = read_json(files[label])
        require(prior.get('global_policy_reference', {}).get('policy_sha256') ==
                PINS['policy'][1], 'Prior frozen {} references another policy'.format(label))
    return files


def verify_reports(files):
    # Reports are generated by Step 3 on two machines. They are not supplied in this ZIP.
    # Merely renaming or duplicating one report cannot prove machine independence;
    # this gate verifies their content identity and consistent artifact checks.
    reports = {}
    actual_hashes = {label: sha(path) for label, path in files.items()}
    for label in ('canonical_v04', 'canonical_v05'):
        # Check the canonical copies from the main data tree, not source_basis only.
        original = BASE.parents[2] / 'themes' / 'candidates'
        canon = original / ('p1a_theme_candidates_v0.4_smoke.jsonl' if label.endswith('v04')
                            else 'p1a_theme_candidates_v0.5_evidence_refined_smoke.jsonl')
        require(canon.is_file(), 'Missing canonical source record {}'.format(canon))
        actual_hashes[label] = sha(canon)
        require(actual_hashes[label] == PINS['v04' if label.endswith('v04') else 'v05'][1],
                'Canonical source changed: {}'.format(canon))
    for tag in ('local', 'sol'):
        path = REPORTS / ('results_' + tag + '.json')
        require(path.is_file(), 'Missing original Step 3 {} report: {}'.format(tag, path))
        r = read_json(path)
        require(r.get('validation_status') == 'PASS', '{}: Step 3 is not PASS'.format(tag))
        require(r.get('check_counts') == EXPECTED_CHECK_COUNTS,
                '{}: checks are not 83/83'.format(tag))
        require(r.get('test_counts') == EXPECTED_TESTS,
                '{}: deterministic test totals changed'.format(tag))
        require(r.get('failed_checks') == [],
                '{}: failed checks present'.format(tag))
        require(r.get('contract_definition') == DEFINITION,
                '{}: definition differs'.format(tag))
        require(r.get('validator_sha256') == PINS['validator'][1],
                '{}: wrong validator version'.format(tag))
        report_sha = r.get('sha256')
        require(isinstance(report_sha, dict), '{}: missing artifact SHA map'.format(tag))
        expected_labels = ('policy','rhetoric','wisdom','epistemic','justice_piety',
                           'worksheet','v04','v05','canonical_v04','canonical_v05')
        for label in expected_labels:
            require(report_sha.get(label) == actual_hashes[label],
                    '{}: artifact fingerprint mismatch {}'.format(tag,label))
        names, checks = r.get('check_names'), r.get('checks')
        require(isinstance(names,list) and len(names) == 83 and
                len(set(names)) == 83 and all(isinstance(n,str) and n for n in names),
                '{}: missing/duplicate check identities'.format(tag))
        require(isinstance(checks,list) and len(checks) == 83 and
                all(isinstance(c,dict) and c.get('status') == 'PASS' for c in checks) and
                [c.get('name') for c in checks] == names,
                '{}: per-check records do not agree with 83/83 identities'.format(tag))
        reports[tag] = (path, r)
    a = reports['local'][1]
    b = reports['sol'][1]
    for key in REPORT_COMPARE_FIELDS:
        require(key in a and key in b and a[key] == b[key],
                'Cross-machine report mismatch: {}'.format(key))
    # Per-check names/states are equal; details are supplementary and may include paths.
    require([(c['name'],c['status']) for c in a['checks']] ==
            [(c['name'],c['status']) for c in b['checks']],
            'Cross-machine per-check statuses differ')
    print('PASS Mac–SOL Step 3: 83/83 each; exact validator, artifact hashes, test counts, check identities and failures')
    return reports


def verify_signoff():
    require(SIGNOFF.is_file(), 'Missing pre-reviewed owner signoff form')
    doc = SIGNOFF.read_text(encoding='utf-8')
    for value in (DEFINITION, CANDIDATE_ID, PINS['justice_piety'][1],
                  PINS['policy'][1], PINS['rhetoric'][1], PINS['wisdom'][1], PINS['epistemic'][1]):
        require(value in doc, 'Signoff lacks pinned definition/source/hash: {}'.format(value[:45]))
    m = re.search(r'^## Contract-owner checklist .*?\n(.*?)^## Decision\s*$',doc,re.M|re.S)
    require(m is not None, 'Cannot find owner approval checklist boundaries')
    found = re.findall(r'^- \[([ xX])\] (.*)$',m.group(1),re.M)
    require(len(found) == len(CHECKLIST),
            'Expected {} owner approval statements, found {}'.format(len(CHECKLIST),len(found)))
    for n, ((tick, actual), expected) in enumerate(zip(found,CHECKLIST), 1):
        require(actual == expected, 'Owner approval statement {} altered'.format(n))
        require(tick.lower() == 'x', 'Owner approval statement {} not checked'.format(n))

    def field(name):
        pattern = r'^\*\*' + re.escape(name) + r':\*\* `([^`]+)`\s*$'
        matches = re.findall(pattern,doc,re.M)
        require(len(matches) == 1, 'Expected exactly one signoff field: {}'.format(name))
        return matches[0]
    require(field('Freeze decision') == 'APPROVE_AND_FREEZE',
            'Freeze decision remains PENDING or is not APPROVE_AND_FREEZE')
    require(field('Contract owner') == OWNER,
            'Contract owner does not match accepted calibration')
    require(field('Owner confirmation (type your full name)') == OWNER,
            'Owner confirmation missing or case-sensitive full name mismatch')
    signed_date = field('Freeze-signoff date (YYYY-MM-DD)')
    require(re.fullmatch(r'\d{4}-\d{2}-\d{2}',signed_date) is not None,
            'Owner signoff date missing/not YYYY-MM-DD')
    date = dt.date.fromisoformat(signed_date)
    require(date >= dt.date(2026,11,21),
            'Freeze signoff cannot precede the approved calibration date')
    print('PASS human signoff: 14/14 owner approvals; date',signed_date)
    return signed_date


def verify():
    files = verify_files()
    reports = verify_reports(files)
    sign_date = verify_signoff()
    return files,reports,sign_date


def freeze(files,reports,signed_date):
    require(not EVIDENCE.exists(),
            'Freeze evidence already exists; refusing to overwrite: {}'.format(EVIDENCE))
    staging = Path(tempfile.mkdtemp(prefix='.justice_piety_freeze_staging_',dir=THEME))
    try:
        snapshots = {}
        inputs = [CONTRACT,CONTRACT.with_suffix('.sha256'),WORKSHEET,SIGNOFF,
                  reports['local'][0],reports['sol'][0]]
        for tag in ('local','sol'):
            report_md = REPORTS / ('report_' + tag + '.md')
            if report_md.is_file():
                inputs.append(report_md)
        for f in inputs:
            require(f.is_file() and f.name not in snapshots,
                    'Missing or duplicate freeze evidence filename {}'.format(f))
            dest = staging / f.name
            shutil.copy2(f,dest)
            snapshots[f.name] = sha(dest)
        attestation = {
            'artifact':'P1A Evidence v0.5.3 Justice and Piety theme-facet contract',
            'schema_version':'v0.3',
            'freeze_state':'HUMAN_APPROVED_FROZEN',
            'owner':OWNER,
            'signoff_date':signed_date,
            'source_candidate_id':CANDIDATE_ID,
            'exact_original_definition':DEFINITION,
            'contract_sha256':PINS['justice_piety'][1],
            'worksheet_sha256':PINS['worksheet'][1],
            'policy_sha256':PINS['policy'][1],
            'prior_frozen_contract_sha256':{k:PINS[k][1] for k in ('rhetoric','wisdom','epistemic')},
            'source_snapshots_sha256':{k:PINS[k][1] for k in ('v04','v05')},
            'step3_validator_sha256':PINS['validator'][1],
            'step4_finalizer_sha256':sha(Path(__file__)),
            'signoff_sha256':sha(SIGNOFF),
            'local_step3_report_sha256':sha(reports['local'][0]),
            'sol_step3_report_sha256':sha(reports['sol'][0]),
            'step3_checks_each':EXPECTED_CHECK_COUNTS,
            'step3_deterministic_tests':EXPECTED_TESTS,
            'cross_machine_comparison':'PASS',
            'provenance':'DEVELOPMENT_SET_INFORMED',
            'snapshotted_file_hashes':snapshots,
            'limitations':('Structural/deterministic regression and literal-span checking do not prove '
                           'philosophical entailment, held-out generalization, or LLM performance.'),
        }
        att = staging / 'justice_piety_freeze_attestation_v0_3.json'
        att.write_text(json.dumps(attestation,indent=2,ensure_ascii=False)+'\n', encoding='utf-8')
        for p in staging.iterdir():
            if p.is_file(): p.chmod(p.stat().st_mode & ~0o222)
        staging.rename(EVIDENCE)
    finally:
        if staging.exists(): shutil.rmtree(staging)
    for p in (CONTRACT,CONTRACT.with_suffix('.sha256'),WORKSHEET,SIGNOFF):
        p.chmod(p.stat().st_mode & ~0o222)
    print('FROZEN: Justice and Piety v0.3 contract, checksum, worksheet, signoff and evidence read-only')
    print('Attestation:',EVIDENCE / 'justice_piety_freeze_attestation_v0_3.json')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--freeze',action='store_true',help='After personal approval and successful verification, freeze this contract only')
    args = ap.parse_args()
    try:
        files,reports,signed_date = verify()
        if args.freeze:
            freeze(files,reports,signed_date)
        else:
            print('VERIFIED: Ready to freeze; nothing changed. Use --freeze after owner approval.')
        return 0
    except (OSError,ValueError,TypeError,KeyError,AttributeError) as exc:
        print('FAIL:',exc,file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
