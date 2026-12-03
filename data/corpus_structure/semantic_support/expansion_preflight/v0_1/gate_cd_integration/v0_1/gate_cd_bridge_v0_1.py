#!/usr/bin/env python3
"""P1A v0.5.3 Gate C/D read-only integration bridge, NOT semantic accuracy evaluation.

Consumes eight v0.3 INQUIRY candidates without changing frozen v0.3 policy or
legacy v0.5.2 scripts. Uses *actual legacy packet-selection functions* for
controlled deterministic integration tests. Decisions are supplied fixtures,
not predicted by a model. A real-corpus/real-tokenizer smoke test is separate.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path
from typing import Any

POLICY_SHA = 'd8e00e5d19ee76e329f35c1e4e586019fd17d64c40c70bc350d877f906256e1d'
LEGACY_RUNNER_SHA = 'bd6d15525bf7f81e4c9831650646c643ee806532b061255e4718469f6ff74dd6'
LEGACY_VALIDATOR_SHA = 'a952ac541cfa057e05177324bd92f5698e8687c4e8345230926eb88a21709f0d'
STAGE = Path('data/corpus_structure/semantic_support/expansion_preflight/v0_1/strict_contracts/eight_v0_3_corrected_v0_2')
FROZEN = Path('data/corpus_structure/semantic_support/contracts/v0_3')
BATCHES = Path('data/corpus_structure/themes/batches/theme_mapping_batches_v0.1.jsonl')
RUNNER = Path('src/corpus_structure/run_p1a_semantic_support_v0_5_2.py')
VALIDATOR = Path('src/corpus_structure/validate_p1a_semantic_support_v0_5_2.py')
REASON_CODES = ('ANAPHORA_DEIXIS','ELLIPTICAL_REPLY','ARGUMENT_DEPENDENCY',
                'SPEAKER_QUOTATION_AMBIGUITY','CHUNK_BOUNDARY_TRUNCATION','LOCAL_DISCOURSE_DEPENDENCY')
LABELS = ('CONTEXT_REQUIRED','CHALLENGES','DIRECT_SUPPORT','QUALIFIED_SUPPORT','RELATED_ONLY','NO_SUPPORT')
LEVELS = ('C0','C1','C2')

class GateError(ValueError):pass

def require(ok: bool, why: str) -> None:
    if not ok: raise GateError(why)

def digest(p: Path) -> str:
    h=hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda:f.read(1024*1024), b''): h.update(block)
    return h.hexdigest()

def load_json(path:Path)->dict[str,Any]:
    obj=json.loads(path.read_text(encoding='utf-8'))
    require(isinstance(obj,dict),f'Expected JSON object in {path}')
    return obj

def load_jsonl(path:Path)->list[dict[str,Any]]:
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]

def import_legacy(repo:Path, verify_source_hashes:bool=True):
    sources=[(RUNNER,LEGACY_RUNNER_SHA),(VALIDATOR,LEGACY_VALIDATOR_SHA)]
    for rel, expected in sources:
        p=repo/rel
        require(p.is_file(),f'Missing historical legacy file {p}')
        if verify_source_hashes:
            require(digest(p)==expected,f'Historical source changed: {rel}; inspect version before reuse')
    p=repo/RUNNER
    spec=importlib.util.spec_from_file_location('p1a_v052_runner_gate_cd',p)
    require(spec is not None and spec.loader is not None, 'Cannot import historical runner')
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    require(tuple(mod.CONTEXT_LEVELS)==LEVELS,'Legacy context levels mismatch')
    require(tuple(mod.CONTEXT_REASON_CODES)==REASON_CODES,'Legacy reason codes mismatch')
    require(mod.MAX_SOURCE_CONTEXT_TOKENS==1600,'Legacy context cap changed')
    for func in ('build_source_index','fit_context_packet','sanitized_payload'):
        require(callable(getattr(mod,func,None)),f'Legacy missing function {func}')
    return mod

def validate_contract(c:dict[str,Any],policy_pin:str=POLICY_SHA)->None:
    required={'schema_name','schema_version','theme_id','theme_label','theme_type','frozen_definition','facets',
              'decisive_obligations','alternative_groups','nondecisive_facets','direct_support_formula',
              'scope_notes','exclusion_notes','global_policy_reference','source_candidate_reference','review_basis','provenance'}
    require(set(c)==required,f"{c.get('theme_id')}: unexpected/missing strict contract fields")
    require(c['schema_name']=='P1A_Evidence_v0.5.3_ThemeFacetContract' and c['schema_version']=='v0.3', 'Schema identity mismatch')
    require(c['theme_type']=='INQUIRY','This bridge is intentionally scoped to eight INQUIRY candidates')
    require(c['global_policy_reference']['policy_sha256']==policy_pin,'Contract policy pin mismatch')
    facets=c['facets'];obs=c['decisive_obligations']
    require(isinstance(facets,list) and len(facets)>=1,'No facets')
    ids=[f.get('facet_id') for f in facets]
    require(ids==[f'F{i+1}' for i in range(len(ids))],'Facet IDs out of sequence')
    require(all(f.get('facet_role')=='REQUIRED' for f in facets),'Only accepted REQUIRED facets are authorized for these eight')
    require(c['alternative_groups']==[] and c['nondecisive_facets']==[], 'Unapproved alternative/nondecisive facets')
    require(obs==[{'obligation_id':f'O{i+1}','type':'FACET','reference':fid} for i,fid in enumerate(ids)],'Obligation graph mismatch')
    require(c['direct_support_formula']==' AND '.join(ids),'Formula inconsistent with exact obligations')
    require(c['provenance']['development_exposure']=='DEVELOPMENT_SET_INFORMED' and
            c['provenance']['eligible_as_held_out_validation_evidence'] is False,'Provenance is overstated')


def load_contracts(repo:Path)->dict[str,dict[str,Any]]:
    base=repo/STAGE
    manifest=load_json(base/'candidate_manifest_v0_2.json')
    require(manifest['policy_sha256']==POLICY_SHA,'Manifest policy SHA mismatch')
    entries=manifest['entries'];require(len(entries)==8,'Require eight candidate entries')
    out={}
    for e in entries:
        p=base/e['filename']
        require(p.is_file() and digest(p)==e['sha256'],f"Changed candidate {e['slug']}")
        c=load_json(p);validate_contract(c)
        require(e['slug']==c['theme_id'],'Manifest theme ID mismatch')
        require(c['theme_id'] not in out,'Duplicate candidate')
        out[c['theme_id']]=c
    courage=out.get('courage_as_multifaceted_quality')
    require(courage is not None and len(courage['facets'])==1 and courage['direct_support_formula']=='F1',
            'Courage one-facet configuration absent/altered')
    return out


def verify_real_policy(repo:Path)->dict[str,Any]:
    path=repo/FROZEN/'policy/p1a_v0_5_3_global_semantic_verification_policy_v0_3.json'
    require(path.is_file() and digest(path)==POLICY_SHA,'Actual frozen v0.3 policy SHA mismatch')
    p=load_json(path)
    inquiry=p['theme_types']['INQUIRY']
    require(inquiry['facet_relations']==['SUPPORTED','NOT_ESTABLISHED'] and
            inquiry['challenge_mode']=='THEME_LEVEL_ONLY' and
            inquiry['theme_level_challenge_target_required'] is True, 'INQUIRY frozen policy differs')
    require(p['facet_and_obligation_policy']['facet_roles']==['REQUIRED','ONE_OF','NONDECISIVE'],'Facet-role policy differs')
    return p


def canonical_packet(raw:dict[str,Any],by_id:dict[str,dict[str,Any]],target_id:str)->None:
    ids=[p['passage_id'] for p in raw['passages']]
    require(len(set(ids))==len(ids),'Duplicate packet passage IDs')
    require(raw['target_passage_id']==target_id,'Unexpected target')
    targets=[p for p in raw['passages'] if p['role']=='TARGET']
    require(len(targets)==1 and targets[0]['passage_id']==target_id,'Exactly one target required')
    for sp in raw['passages']:
        pid=sp['passage_id'];require(pid in by_id,'Packet contains unknown passage')
        cp=by_id[pid]
        require(sp['text']==cp['text'],'Packet source bytes changed')
        if cp.get('text_sha256'):
            actual=hashlib.sha256(cp['text'].encode('utf-8')).hexdigest()
            require(cp['text_sha256']==actual,'Canonical source file contains stale text SHA')


def make_span(p:dict[str,Any],quote:str,occurrence:int=0)->dict[str,Any]:
    require(isinstance(quote,str) and quote and quote.strip(), 'Quote must be nonempty')
    text=p['text'];start=-1
    for _ in range(occurrence+1):
        start=text.find(quote,start+1)
        require(start>=0,'Quoted evidence not found verbatim in authorized passage')
    end=start+len(quote)
    return {'passage_id':p['passage_id'],'start_char':start,'end_char':end,'quote':quote,
            'span_id':f"{p['passage_id']}::chars:{start}-{end}"}


def validate_span(span:dict[str,Any],packet:list[dict[str,Any]],target_id:str)->None:
    expected={'passage_id','start_char','end_char','quote','span_id'}
    require(isinstance(span,dict) and set(span)==expected,'Incorrect source-span structure')
    pid=span['passage_id']
    require(pid==target_id,'Support/challenge evidence must be in TARGET; context neighbors do not supply independent support')
    p=next((x for x in packet if x['passage_id']==pid and x['role']=='TARGET'),None)
    require(p is not None,'Span points to a passage not shown as TARGET')
    a,b=span['start_char'],span['end_char']
    require(isinstance(a,int) and not isinstance(a,bool) and isinstance(b,int) and not isinstance(b,bool), 'Offsets must be integers')
    require(0<=a<b<=len(p['text']),'Offsets out of bounds')
    require(p['text'][a:b]==span['quote'],'Quote not an exact source substring at offset')
    require(span['span_id']==f'{pid}::chars:{a}-{b}','Span ID does not agree with canonical offsets')


def classify(contract:dict[str,Any], packet:list[dict[str,Any]], target_id:str, decision:dict[str,Any])->dict[str,Any]:
    """Deterministic integration interface: consumes explicit *test annotations* only.

    No LLM predictions are made or accepted from these legacy v0.5.2 outputs.
    """
    validate_contract(contract)
    require(isinstance(decision,dict),'Decision must be a dictionary')
    suff=decision.get('context_sufficiency')
    reason=decision.get('context_reason_code')
    require(suff in ('SUFFICIENT','CONTEXT_REQUIRED'),'Invalid context sufficiency')
    if suff=='CONTEXT_REQUIRED':
        require(reason in REASON_CODES,'Context-required reason must be an authorized code')
        return {'label':'CONTEXT_REQUIRED','context_reason_code':reason,'evidence_spans':[]}
    require(reason is None,'Context reason must be null when sufficient')
    challenge=decision.get('theme_level_challenge')
    if challenge is not None:
        require(isinstance(challenge,dict) and set(challenge)=={'target','span'},'Theme challenge must have explicit target and span')
        require(isinstance(challenge['target'],str) and challenge['target'].strip(), 'Challenge must name necessary inquiry framing')
        validate_span(challenge['span'],packet,target_id)
        return {'label':'CHALLENGES','context_reason_code':None,'evidence_spans':[challenge['span']]}
    relations=decision.get('facets')
    require(isinstance(relations,dict) and set(relations)=={f['facet_id'] for f in contract['facets']},'Every required facet must have one relation')
    spans=[];supported=[]
    for f in contract['facets']:
        fid=f['facet_id'];v=relations[fid]
        require(isinstance(v,dict) and set(v)=={'relation','span'},'Facet record must have relation and span')
        require(v['relation'] in ('SUPPORTED','NOT_ESTABLISHED'), 'Facet-level CHALLENGED is prohibited for INQUIRY')
        if v['relation']=='SUPPORTED':
            validate_span(v['span'],packet,target_id)
            spans.append(v['span']);supported.append(fid)
        else:
            require(v['span'] is None, 'NOT_ESTABLISHED facet cannot carry supporting span')
    obligations=contract['decisive_obligations']
    full=all(o['reference'] in supported for o in obligations)
    related=decision.get('related_only',False)
    require(isinstance(related,bool),'related_only must be bool')
    label='DIRECT_SUPPORT' if full else 'QUALIFIED_SUPPORT' if supported else 'RELATED_ONLY' if related else 'NO_SUPPORT'
    return {'label':label,'context_reason_code':None,'evidence_spans':spans}


class FixtureTokenizer:
    """For controlled lightweight tests only, not production Qwen token accounting."""
    def encode(self,text:str,add_special_tokens:bool=False)->list[str]:
        return text.split()


def run_context_flow(legacy:Any,contract:dict[str,Any],item:dict[str,Any],by_id:dict[str,dict[str,Any]],by_source:dict[str,list[dict[str,Any]]],
                     decisions:list[dict[str,Any]],tokenizer:Any)->dict[str,Any]:
    """Execute actual v0.5.2 packet function, using explicit test decisions for each level."""
    require(len(decisions)>=1,'At least one explicit decision required')
    history=[]
    for level,decision in zip(LEVELS,decisions):
        packet,tokens=legacy.fit_context_packet(tokenizer,item,by_source,level)
        payload=legacy.sanitized_payload(item,level,packet)
        canonical_packet(payload,by_id,item['target_passage_id'])
        require(payload['context_level']==level,'Context level changed')
        result=classify(contract,packet,item['target_passage_id'],decision)
        history.append({'level':level,'label':result['label'],'context_reason_code':result['context_reason_code'],
                        'shown_passage_ids':[x['passage_id'] for x in packet],'source_token_count':tokens})
        if result['label']!='CONTEXT_REQUIRED':
            return {'final_label':result['label'],'workflow_status':'RESOLVED','levels':history,'evidence_spans':result['evidence_spans']}
        if level=='C2':
            return {'final_label':'CONTEXT_REQUIRED','workflow_status':'HUMAN_CONTEXT_REVIEW','levels':history,'evidence_spans':[]}
    raise GateError('Test decisions exhausted before a terminal workflow state')


def fixture_tests(repo:Path, contracts:dict[str,dict[str,Any]],legacy:Any)->list[str]:
    """Execute new consumer with actual legacy packet builder, not a local copy."""
    names=[]
    def check(name,condition):
        require(condition,'Fixture assertion failed: '+name)
        names.append(name)
    def rejects(name,call):
        try:call()
        except (GateError,KeyError,TypeError):names.append(name);return
        raise GateError('Negative case did not reject: '+name)
    src='fixture_laches'
    passages=[{'passage_id':f'fixture__p{i:02}','text':text,'paragraph_index':i} for i,text in enumerate([
        'The discussion begins with a question.',
        'Previous speaker asks whether courage can appear in different settings.',
        'Socrates examines courage in battle and in poverty, comparing these different circumstances.',
        'A brief reply depends upon the prior question.',
        'The exchange continues with a new topic.'
    ])]
    batches=[{'source_id':src,'batch_id':'fixture_batch','work':'Laches','passages':passages}]
    by_id,by_source,_=legacy.build_source_index(batches)
    target=by_id['fixture__p02']
    item={'source_id':src,'candidate_id':'synthetic_fixture','work':'Laches','candidate_theme_label':'courage_fixture',
          'candidate_definition':'Fixture only','target_passage_id':target['passage_id']}
    tokenizer=FixtureTokenizer()
    courage=contracts['courage_as_multifaceted_quality']
    for level,expect in zip(LEVELS,[1,3,5]):
        packet,_=legacy.fit_context_packet(tokenizer,item,by_source,level)
        check('packet:'+level, len(packet)==expect and sum(p['role']=='TARGET' for p in packet)==1)
        canonical_packet(legacy.sanitized_payload(item,level,packet),by_id,target['passage_id'])
        check('packet:canonical:'+level,True)
    pkt,_=legacy.fit_context_packet(tokenizer,item,by_source,'C0')
    target_pkt=next(p for p in pkt if p['role']=='TARGET')
    quote='courage in battle and in poverty'
    span=make_span(target_pkt,quote)
    d=lambda rel:'SUPPORTED' if rel else 'NOT_ESTABLISHED'
    one={'context_sufficiency':'SUFFICIENT','context_reason_code':None,
         'facets':{'F1':{'relation':'SUPPORTED','span':span}}}
    missing={'context_sufficiency':'SUFFICIENT','context_reason_code':None,
             'facets':{'F1':{'relation':'NOT_ESTABLISHED','span':None}}}
    check('courage:direct', classify(courage,pkt,target['passage_id'],one)['label']=='DIRECT_SUPPORT')
    check('courage:no-f2',len(one['facets'])==1)
    check('courage:no-support', classify(courage,pkt,target['passage_id'],missing)['label']=='NO_SUPPORT')
    check('courage:related', classify(courage,pkt,target['passage_id'],{**missing,'related_only':True})['label']=='RELATED_ONLY')
    check('courage:possible-answer-disagreement-not-challenges',classify(courage,pkt,target['passage_id'],{**missing,'possible_answer_disagreement':True})['label']!='CHALLENGES')
    named={'context_sufficiency':'SUFFICIENT','context_reason_code':None,'theme_level_challenge':{'target':'necessary inquiry framing','span':span}}
    check('courage:theme-level-challenge', classify(courage,pkt,target['passage_id'],named)['label']=='CHALLENGES')
    check('context:precedence', classify(courage,pkt,target['passage_id'],{**named,'context_sufficiency':'CONTEXT_REQUIRED','context_reason_code':'ELLIPTICAL_REPLY'})['label']=='CONTEXT_REQUIRED')
    decisions=[{'context_sufficiency':'CONTEXT_REQUIRED','context_reason_code':'ELLIPTICAL_REPLY'},
               {'context_sufficiency':'CONTEXT_REQUIRED','context_reason_code':'ARGUMENT_DEPENDENCY'}, one]
    result=run_context_flow(legacy,courage,item,by_id,by_source,decisions,tokenizer)
    check('flow:C0-C1-C2-resolve', result['final_label']=='DIRECT_SUPPORT' and [e['level'] for e in result['levels']]==list(LEVELS))
    unresolved=run_context_flow(legacy,courage,item,by_id,by_source,decisions[:2]+[decisions[0]],tokenizer)
    check('flow:C2-unresolved',unresolved['workflow_status']=='HUMAN_CONTEXT_REVIEW')
    early=run_context_flow(legacy,courage,item,by_id,by_source,[one],tokenizer)
    check('flow:C0-early-resolve',early['final_label']=='DIRECT_SUPPORT' and len(early['levels'])==1)
    rejects('span:quote-mismatch',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':{'F1':{'relation':'SUPPORTED','span':{**span,'quote':'fabricated'}}}}))
    rejects('span:offset-mismatch',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':{'F1':{'relation':'SUPPORTED','span':{**span,'start_char':span['start_char']+1}}}}))
    rejects('span:span-id-mismatch',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':{'F1':{'relation':'SUPPORTED','span':{**span,'span_id':'FAKE'}}}}))
    neighbor=by_id['fixture__p01']; nspan=make_span(neighbor,'Previous speaker')
    rejects('span:neighbor-not-target',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':{'F1':{'relation':'SUPPORTED','span':nspan}}}))
    rejects('challenge:missing-target',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'theme_level_challenge':{'target':'','span':span}}))
    rejects('challenge:missing-span',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'theme_level_challenge':{'target':'necessary inquiry framing','span':None}}))
    rejects('context:missing-reason',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'CONTEXT_REQUIRED','context_reason_code':None}))
    rejects('context:illegal-reason',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'CONTEXT_REQUIRED','context_reason_code':'NONE'}))
    rejects('facet:inquiry-challenged',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':{'F1':{'relation':'CHALLENGED','span':span}}}))
    rejects('facet:invented-f2',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':{'F1':{'relation':'SUPPORTED','span':span},'F2':{'relation':'SUPPORTED','span':span}}}))
    rejects('facet:unsupported-quote',lambda:classify(courage,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':{'F1':{'relation':'SUPPORTED','span':None}}}))
    rejects('flow:insufficient-annotation-steps',lambda:run_context_flow(legacy,courage,item,by_id,by_source,decisions[:2],tokenizer))
    rejects('packet:stale-source-hash',lambda:canonical_packet({'target_passage_id':target['passage_id'],'passages':[{'passage_id':target['passage_id'],'role':'TARGET','text':target['text']}]},
       {target['passage_id']:{**target,'text_sha256':'0'*64}},target['passage_id']))
    # Every two-facet contract is accepted by same generic consumer. No special theme paths.
    for slug,c in sorted(contracts.items()):
        require(c['theme_type']=='INQUIRY','Unknown contract type')
        rels={fid['facet_id']:{'relation':'SUPPORTED','span':span} for fid in c['facets']}
        result=classify(c,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':rels})
        check('all-eight:load-and-support:'+slug,result['label']=='DIRECT_SUPPORT')
        if len(c['facets'])==2:
            rels['F2']={'relation':'NOT_ESTABLISHED','span':None}
            result=classify(c,pkt,target['passage_id'],{'context_sufficiency':'SUFFICIENT','context_reason_code':None,'facets':rels})
            check('two-facet:partial:'+slug,result['label']=='QUALIFIED_SUPPORT')
    return names


def real_corpus_smoke(repo:Path,legacy:Any,require_pinned_tokenizer:bool=False)->dict[str,Any]:
    """No model inference: verifies actual repository batch indexing/payload text.

    Uses a small deterministic tokenizer for structure inspection ONLY, not an
    assertion that the exact frozen Qwen 1600-token cap is validated.
    """
    source=repo/BATCHES
    require(source.is_file(),f'Actual passage batch file missing: {source}')
    batch=load_jsonl(source)
    by_id,by_source,_=legacy.build_source_index(batch)
    require(len(by_id)>0,'No actual passages found')
    chosen=None
    for sid,seq in sorted(by_source.items()):
        if len(seq)>=5:
            for i in range(2,len(seq)-2):
                if 0<len(seq[i].get('text','').split())<500:
                    chosen=(sid,seq,i);break
        if chosen:break
    require(chosen is not None,'No suitable five-passage source sequence found for smoke test')
    sid,seq,i=chosen
    item={'source_id':sid,'candidate_id':'DEVELOPMENT_SMOKE_NO_LABEL','work':seq[i].get('work'),
          'candidate_theme_label':'SMOKE_ONLY','candidate_definition':'SMOKE_ONLY',
          'target_passage_id':seq[i]['passage_id']}
    if require_pinned_tokenizer:
        try:
            from transformers import AutoTokenizer
            tokenizer=AutoTokenizer.from_pretrained(legacy.ANNOTATOR_MODEL,
                       revision=legacy.ANNOTATOR_REVISION,use_fast=True,
                       trust_remote_code=False,local_files_only=True)
        except Exception as e:
            raise GateError('Pinned Qwen tokenizer not locally cached; use SOL or arrange authorized cache: '
                            +str(e)) from e
    else:
        tokenizer=FixtureTokenizer()
    sizes={};ids={};token_counts={}
    for level in LEVELS:
        packet,token_count=legacy.fit_context_packet(tokenizer,item,by_source,level)
        canonical_packet(legacy.sanitized_payload(item,level,packet),by_id,item['target_passage_id'])
        expected_ids,expected_tokens=_independent_expected_packet(tokenizer,item,by_source,level)
        require([p['passage_id'] for p in packet]==expected_ids and token_count==expected_tokens,
                'Runner packet differs from independent legacy validator recomputation')
        sizes[level]=len(packet); ids[level]=[p['passage_id'] for p in packet];token_counts[level]=token_count
    require(ids['C0']==[item['target_passage_id']],'C0 does not consist of target only')
    require(set(ids['C0']).issubset(ids['C1']) and set(ids['C1']).issubset(ids['C2']),'Context levels not nested')
    return {'source_id':sid,'target_passage_id':item['target_passage_id'],'packet_sizes':sizes,
            'token_counts':token_counts,'using_actual_pinned_qwen_tokenizer':require_pinned_tokenizer,
            'validation_scope':('Real canonical source indexing, exact-text C0/C1/C2 and independent validator packet equality. No model labels.' if require_pinned_tokenizer else
                    'Real canonical source indexing and byte-exact C0/C1/C2 packets; synthetic word-token counts, NOT Qwen token counts. No semantic labels.')}


def _independent_expected_packet(tokenizer,item,by_source,level):
    """Call the unchanged historical validator's independently implemented packet calculation."""
    # Set during audit; independent of the runner's fit_context_packet implementation.
    validator=_INDEPENDENT_VALIDATOR
    return validator.exact_expected_packet_ids(tokenizer,item,by_source,level)

_INDEPENDENT_VALIDATOR=None

def audit(repo:Path, run_smoke:bool,require_pinned_tokenizer:bool=False)->dict[str,Any]:
    policy=verify_real_policy(repo)
    cs=load_contracts(repo)
    legacy=import_legacy(repo,True)
    global _INDEPENDENT_VALIDATOR
    sp=importlib.util.spec_from_file_location('p1a_v052_validator_gate_cd',repo/VALIDATOR)
    require(sp is not None and sp.loader is not None,'Cannot import historical validator')
    _INDEPENDENT_VALIDATOR=importlib.util.module_from_spec(sp)
    sp.loader.exec_module(_INDEPENDENT_VALIDATOR)
    names=fixture_tests(repo,cs,legacy)
    report={'status':'PASS_FIXTURE_INTEGRATION', 'contracts':len(cs),'courage_facets':len(cs['courage_as_multifaceted_quality']['facets']),
            'legacy_runner_sha256':digest(repo/RUNNER),'legacy_validator_sha256':digest(repo/VALIDATOR),
            'frozen_policy_sha256':POLICY_SHA, 'fixtures_passed':len(names),'fixture_names':names,
            'real_corpus_smoke':None,
            'limitations':['The old v0.5.2 scripts do not themselves load v0.3 facet contracts.',
                           'This bridge is a new consumer exercised on scripted fixture judgments, not LLM inference.',
                           'Exact spans are canonical character offsets in the TARGET passage, not existing sentence-level span IDs.',
                           'Real tokenizer 1600-token cap not verified by FixtureTokenizer.',
                           'Synthetic test labels are not philosophical accuracy judgments or held-out data.',
                           'The package does not modify existing source files or freeze contracts.']}
    if run_smoke:
        report['real_corpus_smoke']=real_corpus_smoke(repo,legacy,require_pinned_tokenizer)
        report['status']='PASS_FIXTURES_AND_REAL_CORPUS_STRUCTURE_SMOKE'
    return report


def main()->int:
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--repo-root',type=Path,default=Path('.'))
    p.add_argument('--real-corpus-smoke',action='store_true',help='Use real repository batches; no model/true tokenizer labels')
    p.add_argument('--require-pinned-tokenizer',action='store_true',help='With --real-corpus-smoke, recompute exact token counts using pinned Qwen tokenizer from local cache')
    p.add_argument('--json',action='store_true')
    args=p.parse_args()
    if args.require_pinned_tokenizer and not args.real_corpus_smoke:
        p.error('--require-pinned-tokenizer also requires --real-corpus-smoke')
    try:
        r=audit(args.repo_root.resolve(),args.real_corpus_smoke,args.require_pinned_tokenizer)
    except (GateError,KeyError,ValueError,FileNotFoundError,json.JSONDecodeError) as e:
        print('GATE C/D BRIDGE: FAIL — '+str(e),file=sys.stderr);return 1
    if args.json:print(json.dumps(r,indent=2,sort_keys=True))
    else:
        print('GATE C: PASS — eight v0.3 INQUIRY contracts loaded by one consumer; Courage F1 accepted')
        print('GATE D: PASS (CONTROLLED FIXTURES) — real v0.5.2 C0/C1/C2 packet functions, exact target char-spans, context reasons and precedence')
        print('Fixture assertions/negative tests:',r['fixtures_passed'])
        if r['real_corpus_smoke']:
            print('REAL CORPUS STRUCTURE SMOKE: PASS —',r['real_corpus_smoke']['target_passage_id'],r['real_corpus_smoke']['packet_sizes'], 'pinned Qwen tokenizer:',r['real_corpus_smoke']['using_actual_pinned_qwen_tokenizer'])
        print('LIMITATIONS: No actual model judgments, Qwen-tokenizer cap confirmation, or source-system span-ID integration')
        print('STATUS:',r['status'])
    return 0

if __name__=='__main__':raise SystemExit(main())
