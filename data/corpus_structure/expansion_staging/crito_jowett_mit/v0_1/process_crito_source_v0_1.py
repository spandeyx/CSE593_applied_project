#!/usr/bin/env python3
"""Pre-canonical, auditable preparation of user-supplied MIT-cache Crito Jowett text.

Only the source file is read. No corpus/index/model/contract is edited.
The EDITED_REVIEW version makes exactly four disclosed repairs. Source-fidelity
version retains all words/punctuation except reflowing line wraps and converting
speaker labels. Neither version has been mapped to the repository's canonical
passage schema or verified Stephanus references.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

VERSION='0.1'
SOURCE_ID='plato_crito_jowett_mit_ica'
PREFIX='cr...'
TURN_RE=re.compile(r'(?m)^(Socrates\.|Crito\.|Soc\.|Cr\.)[ \t]+')
SPEAKERS={'Socrates.':'SOCRATES','Soc.':'SOCRATES','Crito.':'CRITO','Cr.':'CRITO'}
# Three transcription errors are corroborated in another Jowett rendering
# at https://hume.ucdavis.edu/phi001/crito.htm; the punctuation repair
# is editorial and is explicitly *not* claimed as a verified source reading.
REPAIRS=[
 ('affcting', 'affecting', 'word_typo_independently_corroborated', 'https://hume.ucdavis.edu/phi001/crito.htm'),
 ('shan not', 'shall not', 'word_typo_independently_corroborated', 'https://hume.ucdavis.edu/phi001/crito.htm'),
 ('law would sar', 'law would say', 'word_typo_independently_corroborated', 'https://hume.ucdavis.edu/phi001/crito.htm'),
 ('moreover. I have', 'moreover, I have', 'editorial_punctuation_fix', 'https://plato-scroll.com/s/crito-b/'),
]


def sha(raw: bytes) -> str:
 return hashlib.sha256(raw).hexdigest()


def process(input_path: Path, out_dir: Path) -> dict:
 original_bytes=input_path.read_bytes()
 raw=original_bytes.decode('utf-8')
 assert raw.isascii(), 'Unexpected characters in source; extraction policy requires review'
 # This is a Google-cache HTML wrapper; extract only the actual source PRE.
 m=re.search(r'(?s)<pre>(.*?)</pre>',raw,re.I)
 if not m or len(re.findall(r'(?is)<pre>',raw))!=1:
  raise RuntimeError('Expected exactly one <pre> block: source format has changed')
 pre=m.group(1)
 start_match=re.search(r'(?m)^Socrates\. WHY have you come at this hour',pre)
 end_match=re.search(r'(?m)^THE END[ \t]*$',pre)
 if not start_match or not end_match or end_match.start()<=start_match.start():
  raise RuntimeError('Opening/closing anchors not found')
 body=pre[start_match.start():end_match.start()]
 base=m.start(1)+start_match.start()
 found=list(TURN_RE.finditer(body))
 if len(found)!=95:
  raise RuntimeError(f'95 turns expected, found {len(found)}; manual review required')
 raw_labels=Counter(g.group(1) for g in found)
 if dict(raw_labels)!={'Socrates.':1,'Crito.':1,'Soc.':47,'Cr.':46}:
  raise RuntimeError(f'Unexpected speaker distribution: {dict(raw_labels)}')

 records=[]; raw_texts=[]; edit_texts=[]
 for idx,match in enumerate(found,1):
  next_char=found[idx].start() if idx<len(found) else len(body)
  raw_body=body[match.end():next_char]
  clean=re.sub(r'\s+',' ',raw_body).strip()
  if not clean:
   raise RuntimeError('Empty turn '+str(idx))
  speaker=SPEAKERS[match.group(1)]
  faithful=f'{speaker}: {clean}'
  edited=faithful
  matches=[]
  for old,new,category,reference in REPAIRS:
   c=edited.count(old)
   if c:
    if c!=1:
     raise RuntimeError(f'Ambiguous correction occurrence: {old}: {c}')
    position=edited.index(old)
    edited=edited.replace(old,new,1)
    matches.append({'old':old,'new':new,'category':category,'reference':reference,
                    'original_turn_offset':position,'turn_id':f'crito_t{idx:03d}'})
  records.append({
   'record_type':'precanonical_dialogue_turn',
   'turn_id':f'crito_t{idx:03d}',
   'source_id':SOURCE_ID,
   'work':'Crito','author':'Plato','translator':'Benjamin Jowett',
   'dramatic_speaker':speaker, 'raw_speaker_label':match.group(1),
   'raw_turn_start_char':base+match.start(),
   'raw_turn_end_char':base+next_char,
   'raw_speech_start_char':base+match.end(),
   'source_speech_sha256':sha(raw_body.encode('utf-8')),
   'source_speech_verbatim':raw_body,
   'text_source_fidelity':clean,
   'text_edited_review':edited[len(speaker)+2:],
   'text_source_fidelity_sha256':sha(clean.encode()),
   'text_edited_review_sha256':sha(edited[len(speaker)+2:].encode()),
   'contains_embedded_laws_voice':idx in (87,89,91,93),
   'embedded_voice_note':('Socrates speaks an imagined speech by the personified Laws of Athens; do not assign a separate dramatic speaker' if idx in (87,89,91,93) else None),
   'repairs':matches,
   'canonical_passage_id':None,
   'stephanus_reference':None,
  })
  # Source excerpts are independently anchored into the original source bytes.
  assert raw[records[-1]['raw_speech_start_char']:records[-1]['raw_turn_end_char']]==raw_body
  raw_texts.append(faithful)
  edit_texts.append(edited)
 faithful='\n\n'.join(raw_texts)+'\n'
 edited='\n\n'.join(edit_texts)+'\n'
 all_repairs=[r for rec in records for r in rec['repairs']]
 if Counter(r['old'] for r in all_repairs)!=Counter({x[0]:1 for x in REPAIRS}):
  raise RuntimeError('Expected exactly four known corrections; manual review required')
 # Difference proof: no unlogged character changes between normalized and edited.
 reconstructed=faithful
 for old,new,_,_ in REPAIRS:
  assert reconstructed.count(old)==1
  reconstructed=reconstructed.replace(old,new,1)
 assert reconstructed==edited
 assert all(rec['dramatic_speaker'] in ('SOCRATES','CRITO') for rec in records)
 assert len(records)==len(re.findall(r'(?m)^(?:SOCRATES|CRITO): ',edited))
 assert not any(v in edited for v in ('Google is not affiliated','<html>','THE END','World Wide Web presentation'))
 assert edit_texts[0].startswith('SOCRATES: WHY have you come')
 assert edit_texts[-1]=='SOCRATES: Then let me follow the intimations of the will of God.'
 counts=Counter(rec['dramatic_speaker'] for rec in records)
 out_dir.mkdir(parents=True,exist_ok=True)
 files={
  'source_fidelity':out_dir/'crito_jowett_mit_SOURCE_FIDELITY_v0_1.txt',
  'edited_review':out_dir/'crito_jowett_mit_EDITED_REVIEW_v0_1.txt',
  'turn_records':out_dir/'crito_jowett_mit_PRECANONICAL_TURNS_v0_1.jsonl',
  'correction_log':out_dir/'crito_jowett_mit_CORRECTIONS_v0_1.json',
  'manifest':out_dir/'crito_jowett_mit_SOURCE_MANIFEST_v0_1.json',
  'qa_report':out_dir/'crito_jowett_mit_QA_REPORT_v0_1.md',
 }
 for name,text in (('source_fidelity',faithful),('edited_review',edited)):
  files[name].write_text(text,encoding='utf-8')
 files['turn_records'].write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
 files['correction_log'].write_text(json.dumps({'version':VERSION,'edits':all_repairs,
   'policy':'All four corrections are reviewable; 3 independent typo corroborations, 1 editorial punctuation decision. Raw source preserved unchanged.'},indent=2)+'\n',encoding='utf-8')
 digest={label:sha(p.read_bytes()) for label,p in files.items() if label not in ('manifest','qa_report')}
 manifest={
  'schema':'videoavatar_crito_source_processing_manifest_v0_1',
  'processing_status':'PRECANONICAL_SOURCE_PROCESSED_HUMAN_REVIEW_REQUIRED',
  'canonical_ingestion_status':'NOT_INGESTED',
  'canonical_schema_compatibility':'NOT_VERIFIED_AGAINST_REAL_REPO_CANONICAL_BATCH_SCHEMA',
  'canonical_index_status':'NOT_BUILT',
  'DAPT_and_P1A':'UNCHANGED',
  'author':'Plato','work':'Crito','translator':'Benjamin Jowett',
  'proposed_source_id':SOURCE_ID,
  'source_type':'Google cached snapshot of MIT Internet Classics Archive',
  'source_site':'https://classics.mit.edu/Plato/crito.html',
  'source_original_text_location':'http://classics.mit.edu/Plato/crito.1b.txt',
  'input_file_name':input_path.name,
  'input_sha256':sha(original_bytes),
  'raw_input_bytes':len(original_bytes),
  'dramatic_turns':len(records),
  'dramatic_speaker_counts':dict(counts),
  'word_count_edited':len(edited.split()),
  'word_count_source_fidelity':len(faithful.split()),
  'source_char_span':[base,base+len(body)],
  'no_synthetic_stephanus_citations':True,
  'embedded_voice_policy':'Dramatic speaker remains SOCRATES for imagined Laws of Athens speeches, marked for independent review',
  'line_wrap_policy':'Join source hard-wraps within each turn with single spaces; separate turns by blank line',
  'speaker_normalization':'Socrates./Soc. -> SOCRATES:; Crito./Cr. -> CRITO:',
  'edit_policy':'Only four documented substitutions applied to EDITED_REVIEW; SOURCE_FIDELITY preserves original words/punctuation',
  'repair_count':len(all_repairs),'repair_types':dict(Counter(r['category'] for r in all_repairs)),
  'artifacts_sha256':digest,
  'source_qa_references':['https://hume.ucdavis.edu/phi001/crito.htm','https://plato-scroll.com/s/crito-b/'],
  'remaining_issues':['Human approval of punctuation edit', 'Exact canonical ingestion and segmentation schema not provided', 'No verified Stephanus mapping', 'Do not present edited text as literal byte-verbatim MIT source', 'No application-wide S1 freeze or corpus reindex performed'],
 }
 files['manifest'].write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
 report=f'''# Crito — Source processing QA v0.1

**Status:** Precanonical source prepared; **not yet ingested, indexed, or frozen**.

## Input and identification
- Work: Plato, *Crito*; Benjamin Jowett translation.
- Input: `{input_path.name}` (MIT Internet Classics Archive text inside a Google-cache HTML wrapper).
- Input SHA-256: `{manifest['input_sha256']}`.
- Proposed source ID: `{SOURCE_ID}` (not a Gutenberg edition identifier).
- First/last dialogue turns: checked against the input.

## Results
- **{len(records)} recoverable dramatic turns**: {counts['SOCRATES']} Socrates, {counts['CRITO']} Crito.
- No empty turns or unknown dramatic speaker labels.
- Wrapper, source header, and copyright/footer omitted from dialogue text.
- Speaker aliases normalized to `SOCRATES:` and `CRITO:`; intra-turn hard wraps joined without changing word order.
- All turn records anchored to explicit source-file character offsets; the raw speech is included for lossless source audit.
- **Four explicitly logged proposed corrections** ({sum(r['category'].startswith('word_typo') for r in all_repairs)} independently corroborated word typos; {sum(r['category']=='editorial_punctuation_fix' for r in all_repairs)} editorial punctuation fix).
- The edited file can be recreated exactly by applying only the logged substitutions to the source-fidelity file.
- Personified **Laws of Athens** inside Socrates' turns ({', '.join(r['turn_id'] for r in records if r['contains_embedded_laws_voice'])}) flagged; not declared an independent dramatic speaker.
- No fabricated Stephanus citations or canonical passage IDs.

## Edits requiring a human signoff
| Before | After | Basis |
|---|---|---|
'''
 for r in all_repairs:
  report+=f"| `{r['old']}` | `{r['new']}` | {r['category']} ({r['turn_id']}) |\n"
 report+='''
Three word repairs have corroboration in a Jowett transcription hosted at UC Davis. The punctuation repair is editorial, motivated by syntax and a differently worded Jowett version with the corrected punctuation; it must be approved or rejected explicitly, not represented as certain MIT transcription evidence.

## Release boundary
These are **pre-canonical source preparation outputs**, not drop-in replacements for the 24 existing canonical batches. The existing segmentation algorithm and field schema have not been supplied; the 95 dramatic turns are not necessarily equivalent to canonical retrieval passages. Before including this work in S1, compare the real frozen ingestion schema, assign stable passage IDs through that exact procedure, prepare a separate corpus snapshot and BM25 index, and perform exact-span and attribution checks. Preserve the old corpus and evaluation fingerprints. DAPT checkpoints and P1A contracts are not modified.
'''
 files['qa_report'].write_text(report,encoding='utf-8')
 print(json.dumps({'status':'PASS_PRECANONICAL_SOURCE_PROCESSING','turns':len(records),
  'speakers':dict(counts),'source_sha256':manifest['input_sha256'],
  'fidelity_sha256':digest['source_fidelity'],'edited_sha256':digest['edited_review'],
  'corrections':len(all_repairs),'out_dir':str(out_dir)},indent=2))
 return manifest

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--input',type=Path,required=True)
 p.add_argument('--out-dir',type=Path,required=True)
 a=p.parse_args()
 process(a.input,a.out_dir)
