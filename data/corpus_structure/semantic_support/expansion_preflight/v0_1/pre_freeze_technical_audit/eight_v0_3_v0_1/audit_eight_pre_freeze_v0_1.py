#!/usr/bin/env python3
"""Read-only pre-freeze technical audit for the eight P1A v0.3 candidates.

This runs the already-validated candidate checker in no-report mode and checks
existing Mac/SOL reports. It inventories likely downstream consumers WITHOUT
executing them. It never writes to the repository or alters frozen artifacts.

PASS of synthetic checks is NOT evidence of integration with downstream readers.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

STAGE = Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2')
FROZEN = Path('data/corpus_structure/semantic_support/contracts/v0_3')
SCAN_DIRS = ('src', 'jobs', 'scripts', 'configs')
PATTERNS = (
    re.compile(r'\bdecisive_obligations\b'),
    re.compile(r'\bdirect_support_formula\b'),
    re.compile(r'\btheme_facet_contract\b'),
    re.compile(r'\bcontext_reason_code\b'),
    re.compile(r'\bcontext_level\b'),
    re.compile(r'\btheme_type\b'),
    re.compile(r"[\[\(]\s*['\"]F2['\"]\s*[\]\)]"),
    re.compile(r'len\([^\n]{0,120}(?:facets|obligations)[^\n]{0,100}\)\s*(?:==|>=|>)\s*2'),
)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(test, message):
    if not test: raise ValueError(message)


def load(p):
    return json.loads(p.read_text(encoding='utf-8'))


def get_builder(path):
    require(path.is_file(), f'Missing original candidate validator: {path}')
    spec = importlib.util.spec_from_file_location('p1a_existing_eight_candidate_validator', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def inventory_consumers(root):
    """Potential matches only; not a proof of which modules run in production."""
    candidates = []
    for d in SCAN_DIRS:
        base = root / d
        if not base.is_dir(): continue
        for p in base.rglob('*'):
            if p.suffix not in ('.py','.js','.ts','.tsx'):continue
            if set(p.parts) & {'.venv','venv','__pycache__','.git','node_modules'}:continue
            try:
                if p.stat().st_size>300_000:continue
                lines=p.read_text(encoding='utf-8',errors='replace').splitlines()
            except OSError:continue
            hits=[]
            for n,line in enumerate(lines,1):
                if any(x.search(line) for x in PATTERNS):
                    hits.append({'line':n,'excerpt':line.strip()[:160]})
            if hits:
                candidates.append({'file':str(p.relative_to(root)),'hits':hits[:6],'total_hits':len(hits)})
    return sorted(candidates,key=lambda v:(-v['total_hits'],v['file']))


def report_consistency(stage, builder):
    a,b=stage/'reports/results_local.json', stage/'reports/results_sol.json'
    require(a.is_file() and b.is_file(), 'Missing local or SOL report — obtain original reports first')
    # Existing implementation compares report contents and fails if an identity differs.
    builder.compare(a,b)
    data=load(a)
    require(data.get('checks_passed')==243, 'Expected 243 synthetic checks for the current package')
    require(data.get('failed_checks')==[], 'Unexpected failed checks in report')
    require(len(set(data.get('check_names',[])))==243, 'Test identities not unique or missing')
    return data


def read_policy(root,expected_sha):
    p=root/FROZEN/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
    require(p.is_file() and sha(p)==expected_sha, 'Frozen policy file/hash does not match pinned v0.3')
    obj=load(p)
    inquiry=obj['theme_types']['INQUIRY']
    require(inquiry['facet_relations']==['SUPPORTED','NOT_ESTABLISHED'],'INQUIRY facet statuses differ from frozen policy')
    require(inquiry['challenge_mode']=='THEME_LEVEL_ONLY','INQUIRY challenge mode differs from frozen policy')
    require(inquiry['theme_level_challenge_target_required'] is True,'INQUIRY challenge target not required')
    require(obj['facet_and_obligation_policy']['facet_roles']==['REQUIRED','ONE_OF','NONDECISIVE'], 'Facet roles differ')
    for name in ('context_policy','evidence_policy','workflow_policy','deterministic_aggregation','semantic_labels'):
        require(name in obj, f'Frozen policy lacks section {name}')
    return obj


def run(root):
    stage=root/STAGE
    prepath=stage/'reference_manifest_v0_2.json'
    manifestpath=stage/'candidate_manifest_v0_2.json'
    require(prepath.is_file() and manifestpath.is_file(), 'Eight candidate package/manifests not installed in project root')
    pre=load(prepath)
    manifest=load(manifestpath)
    module=get_builder(stage/'validation/build_and_validate_eight_v0_2.py')
    require(manifest.get('package')=='eight_v0_3_corrected_v0_2','Wrong runtime package')
    print('=== GATE A: EXISTING VALIDATED CANDIDATE REPLAY (READ ONLY) ===')
    # On Mac, full upstream checks. No write_report, no source/frozen mutations.
    current=module.validate(root,tag='audit',write_report=False,portable=False)
    recorded=report_consistency(stage,module)
    for key in ('validator_sha256','candidate_sha256','owner_signoff_sha256','policy_sha256','check_names'):
        require(current[key]==recorded[key],f'Current replay differs from signed Mac/SOL reports: {key}')
    require(current['checks_passed']==recorded['checks_passed']==243,'Synthetic check count drift')
    print('GATE A: PASS — eight hashed candidates; real owner worksheet; 243 checks; existing Mac/SOL identity')

    print('\n=== GATE B: POLICY AND COURAGE CONTRACT PROJECTION ===')
    policy=read_policy(root,pre['policy_sha256'])
    courage_entry=next((e for e in manifest['entries'] if e['slug']=='courage_as_multifaceted_quality'),None)
    require(courage_entry is not None,'Missing Courage candidate')
    couragefile=stage/courage_entry['filename']
    require(sha(couragefile)==courage_entry['sha256'],'Courage candidate bytes differ from manifest')
    courage=load(couragefile)
    require(len(courage['facets'])==1 and courage['facets'][0]['facet_id']=='F1' and courage['facets'][0]['facet_role']=='REQUIRED','Courage F1 structure changed')
    require(courage['decisive_obligations']==[{'obligation_id':'O1','type':'FACET','reference':'F1'}], 'Courage obligation differs')
    require(courage['direct_support_formula']=='F1','Courage must have F1-only full-support formula')
    require(courage['theme_type']=='INQUIRY','Courage theme type changed')
    print('GATE B: PASS — frozen policy identity/sections and approved Courage one-facet candidate structure')
    print('LIMITATION: this verifies contract structure and a synthetic model, NOT a downstream consumer or live C0/C1/C2 pathway')

    print('\n=== GATE C: DOWNSTREAM CONSUMER DISCOVERY ===')
    hits=inventory_consumers(root)
    print('Potential source-code consumers found:',len(hits))
    for item in hits[:30]:
        print('CONSUMER?',item['file'],'('+str(item['total_hits'])+' matches)')
        for h in item['hits'][:2]:print(' ',h['line'],h['excerpt'])
    if len(hits)>30:print('Additional source files omitted:',len(hits)-30)
    print('GATE C: UNVERIFIED — search hits are not executed consumer-level integration tests.')
    print('The existing theme-specific validators need NOT be repurposed to accept other theme IDs.')
    print('To certify a downstream consumer, record its exact version, command, fixture, result, and a one-facet Courage acceptance/rejection test.')

    print('\n=== GATE D: CONTEXT/EXACT-SPAN END-TO-END INTEGRATION ===')
    print('GATE D: NOT_DEMONSTRATED — the 243 checks test a local classifier model, not actual passage retrieval and consumer wiring.')
    print('Required fixtures: C0 pass, C1/C2 escalation, missing indispensable context + reason code, exact authorized span, quote mismatch rejection,')
    print('theme-level challenge target and supporting span, denial of a possible answer not auto-CHALLENGES, and single-facet Courage support/absence.')
    print('\nPRE-FREEZE TECHNICAL AUDIT: PARTIAL_PASS — frozen hashes/reproducibility valid; runtime consumer and passage-context integration require real test evidence.')
    print('No files modified; no new owner approval/freeze authorized.')
    return 0


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo-root',default='.')
    a=ap.parse_args()
    try:
        return run(Path(a.repo_root).resolve())
    except (OSError,ValueError,KeyError,TypeError,IndexError) as e:
        print('PRE-FREEZE TECHNICAL AUDIT: FAILED PREREQUISITE —',str(e),file=sys.stderr)
        return 1


if __name__=='__main__':raise SystemExit(main())
