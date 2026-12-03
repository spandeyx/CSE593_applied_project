#!/usr/bin/env python3
"""Read-only Gate C/D evidence consolidation for the eight v0.3 development contracts.

This audit DOES NOT freeze contracts or certify philosophical accuracy.
A separate report is written exclusively to a new path after full validation.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

BASE = Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1/gate_cd_integration')
OLD = BASE/'v0_2/development_runs'
NEW = BASE/'v0_3/development_runs'
V03 = BASE/'v0_3/source_model_bridge_v0_3.py'
COURAGE='courage_as_multifaceted_quality'
TARGET='plato_laches_jowett_gutenberg_1584__p00082'

class AuditError(ValueError): pass

def need(c, msg):
    if not c: raise AuditError(msg)

def sha_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()

def load(p):
    need(p.is_file(),f'Missing evidence file {p}')
    return json.loads(p.read_text(encoding='utf-8'))

def load_bridge(p):
    spec=importlib.util.spec_from_file_location('gate_d_v03_audit_lib',p)
    need(spec is not None and spec.loader is not None,f'Unable to import {p}')
    mod=importlib.util.module_from_spec(spec)
    sys.modules[spec.name]=mod
    spec.loader.exec_module(mod)
    return mod

def perform(repo):
    m=load_bridge(repo/V03)
    b,legacy,policy,contracts=m.host(repo)
    by_id,by_source,_=m.index_source(repo,legacy,b)
    target=by_id[TARGET]
    need(target['source_id']==contracts[COURAGE]['source_candidate_reference']['source_id'], 'Wrong Courage source')
    baseline=[]
    for name,theme,label in (
        ('courage_dev_qwen_run_001.json',COURAGE,'CONTEXT_REQUIRED'),
        ('virtue_dev_qwen_run_001.json','nature_of_virtue','NO_SUPPORT')):
        path=repo/OLD/name;data=load(path)
        need(data.get('status')=='PASS_MODEL_OUTPUT_VALIDATED' and data.get('theme_id')==theme and data.get('final',{}).get('label')==label,
             f'Unexpected original baseline result: {name}')
        need(data.get('model_revision')==m.MODEL_REVISION and data.get('policy_sha256')==b.POLICY_SHA, f'Baseline identity wrong {name}')
        need([e['level'] for e in data['events']]==['C0','C1','C2'],f'Baseline contexts differ {name}')
        baseline.append({'artifact':str(path.relative_to(repo)),'sha256':sha_file(path),
                         'model_output_status':data['status'],'final':data['final'],
                         'evidence_count':sum(len(e.get('verified_evidence',[])) for e in data['events'])})

    original=repo/OLD/'courage_p00082_positive_dev_001.json'
    rejected=load(original)
    need(rejected.get('status')=='REJECTED_MODEL_OUTPUT' and rejected['target_passage_id']==TARGET,'Original rejected trace mismatch')
    need(rejected['canonical_target_text_sha256']==m.hash_text(target['text']),'Canonical target fingerprint changed')
    raw=m.json_no_duplicates(rejected['events'][0]['raw_model_text'])
    original_quote=raw['facets']['F1']['evidence']['quote']
    need(raw['facets']['F1']['relation']=='SUPPORTED', 'Original model did not propose F1 supported')
    need(original_quote not in target['text'], 'Original rejected quote is now exact: verify source version')
    need(' '.join(original_quote.split()) in ' '.join(target['text'].split()),'Original rejected quotation differs beyond whitespace')
    need('Quoted evidence is not in canonical TARGET' in str(rejected['events'][0].get('rejection','')),
         'Original rejection reason differs')
    rejected_report={'artifact':str(original.relative_to(repo)),'sha256':sha_file(original),
                     'status':rejected['status'],'reason':rejected['events'][0]['rejection'],
                     'source_text_sha256_matches':True,'flattened_quote_rejected':True,
                     'provenance':'UNMODIFIED_QWEN_OUTPUT_REJECTED'}

    manual_path=repo/OLD/'courage_p00082_exact_quote_manual_replay_v0_1.json'
    manual=load(manual_path)
    packet,_,_=m.get_packet(b,legacy,b.FixtureTokenizer(),m.target_item(contracts[COURAGE],target),by_id,by_source,'C0')
    manual_result,manual_meta=m.classify_raw(json.dumps(manual,ensure_ascii=False),contracts[COURAGE],target,b,packet)
    need(manual_result['label']=='DIRECT_SUPPORT' and len(manual_meta['verified_evidence'])>=1,
         'Manual replay fixture no longer produces exact supported evidence')
    manual_report={'artifact':str(manual_path.relative_to(repo)),'sha256':sha_file(manual_path),
                   'result':manual_result['label'],'verified_spans':manual_meta['verified_evidence'],
                   'provenance':'MANUAL_REPAIR_FIXTURE_NOT_LIVE_MODEL_OUTPUT'}

    new_path=repo/NEW/'courage_p00082_qwen_v03_001.json'
    live=load(new_path)
    need(live.get('bridge_version')=='v0.3_exact_source_copy_aids' and
         live.get('base_v0_2_source_sha256')=='3febbe8572ec3c28580a2e29a6f9288d84d8aea2e54a0cc03be13eb5c111a5b1',
         'Run does not have v0.3 prompt provenance')
    need(live.get('model_revision')==m.MODEL_REVISION and live.get('tokenizer_revision')==m.MODEL_REVISION,
         'Live model/tokenizer is not the pinned revision')
    need(live.get('policy_sha256')==b.POLICY_SHA,'Live frozen-policy SHA differs')
    need(live['target_passage_id']==TARGET and live.get('canonical_target_text_sha256')==m.hash_text(target['text']),
         'Live source identity differs')
    manifest=b.load_json(repo/b.STAGE/'candidate_manifest_v0_2.json')
    matched=next(e for e in manifest['entries'] if e['slug']==COURAGE)
    need(live.get('candidate_json_sha256')==b.digest(repo/b.STAGE/matched['filename']),
         'Live contract candidate SHA differs')
    events=[];final_class=None
    pinned=m.pinned_tokenizer(legacy)
    item=m.target_item(contracts[COURAGE],target)
    for i,event in enumerate(live['events']):
        need(event['level']==m.LEVELS[i],'Unexpected context ordering in live trace')
        packet,payload,count=m.get_packet(b,legacy,pinned,item,by_id,by_source,event['level'])
        msgs=m.make_prompts(contracts[COURAGE],payload)
        expected=m.hash_text(json.dumps(msgs,ensure_ascii=False,sort_keys=True))
        need(expected==event['prompt_sha256'],'Live prompt hash does not match v0.3 template')
        need(event['source_token_count']==count and event['passage_ids']==[p['passage_id'] for p in packet],
             'Live source/context accounting differs')
        need(event.get('truncated_at_limit') is False,'Live generation truncated')
        row={'level':event['level'],'prompt_sha256':expected,'generated_tokens':event['generated_tokens']}
        try:
            classified,meta=m.classify_raw(event['raw_model_text'],contracts[COURAGE],target,b,packet)
            need(classified==event.get('classification'), 'Live recorded classification differs from deterministic replay')
            need(meta['verified_evidence']==event.get('verified_evidence'), 'Live evidence differs from independent replay')
            row['label']=classified['label']
            row['verified_spans']=meta['verified_evidence']
            final_class=classified
        except (m.EvidenceError,b.GateError,AuditError,TypeError,KeyError,ValueError) as exc:
            row['rejection']=str(exc)
            need(event.get('rejection')==str(exc), 'Live stored rejection differs from audit replay')
            events.append(row)
            break
        events.append(row)
        if classified['label']!='CONTEXT_REQUIRED':break
    positive_ok=(live['status']=='PASS_MODEL_OUTPUT_VALIDATED' and
                 live.get('final',{}).get('label')=='DIRECT_SUPPORT' and
                 final_class is not None and final_class['label']=='DIRECT_SUPPORT' and
                 any(e.get('verified_spans') for e in events))
    live_report={'artifact':str(new_path.relative_to(repo)),'sha256':sha_file(new_path),
                 'status':live['status'],'recorded_final':live.get('final'),
                 'event_replay':events,'live_positive_supported':positive_ok}
    status='PASS_LIVE_POSITIVE_EVIDENCE_INTEGRATION' if positive_ok else 'INCOMPLETE_LIVE_POSITIVE_EVIDENCE_INTEGRATION'
    return {'audit_version':'v0.3','status':status,'scope':'DEVELOPMENT_TECHNICAL_INTEGRATION_NOT_SEMANTIC_ACCURACY',
            'frozen_policy_sha256':b.POLICY_SHA,'candidate_count':len(contracts),
            'baseline_real_inference':baseline,'original_strict_rejection':rejected_report,
            'manual_replay_separate_provenance':manual_report,
            'fresh_v03_real_model_inference':live_report,
            'freeze_readiness':'NOT_AUTHORIZED_OR_CERTIFIED',
            'remaining_freeze_gates':['Independent Mac/SOL verification of updated v0.3 technical evidence',
                                      'Final consumer/integration signoff and known limitations review',
                                      'One exact-hash owner authorization covering all eight candidate contracts',
                                      'Eight traceable freeze attestations and rechecking four original frozen contracts'],
            'limitations':['These examples use development passages and do not measure semantic accuracy.',
                           'Derived character spans are not pre-existing canonical sentence/span IDs.',
                           'A single real positive outcome does not establish model reliability across all themes.',
                           'No immutable contract or global-policy files are modified by this audit.']}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',type=Path,default=Path('.'))
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    try:
        repo=a.repo_root.resolve()
        result=perform(repo)
        out=a.out if a.out.is_absolute() else repo/a.out
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('x',encoding='utf-8') as f:
            json.dump(result,f,indent=2,ensure_ascii=False,sort_keys=True)
            f.write('\n')
        print('GATE C/D EVIDENCE:',result['status'])
        print('Eight contract identities:',result['candidate_count'])
        print('Original Courage/Virtue baselines: verified')
        print('Strict rejection: verified and preserved')
        print('Manual exact replay: verified and correctly labeled as manual')
        print('Fresh model evidence validated:',result['fresh_v03_real_model_inference']['live_positive_supported'])
        print('FREEZE READINESS:',result['freeze_readiness'])
        print('Report:',out)
        return 0 if result['status']=='PASS_LIVE_POSITIVE_EVIDENCE_INTEGRATION' else 2
    except (AuditError,ValueError,KeyError,TypeError,FileNotFoundError,RuntimeError) as exc:
        print('GATE C/D EVIDENCE AUDIT: FAIL —',exc,file=sys.stderr)
        return 1
if __name__=='__main__':sys.exit(main())
