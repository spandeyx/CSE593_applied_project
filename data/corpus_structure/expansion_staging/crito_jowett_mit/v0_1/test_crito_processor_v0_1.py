import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parent
SPEC=importlib.util.spec_from_file_location('processor',ROOT/'process_crito_source_v0_1.py')
PROC=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PROC)
RAW=ROOT/'cr..._raw_source_original.txt'

class CritoProcessingTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory()
  cls.out=Path(cls.tmp.name)
  cls.manifest=PROC.process(RAW,cls.out)
  cls.records=[json.loads(line) for line in (cls.out/'crito_jowett_mit_PRECANONICAL_TURNS_v0_1.jsonl').read_text().splitlines()]
  cls.raw=RAW.read_text()

 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()

 def test_fidelity_provenance_and_offsets(self):
  self.assertEqual(self.manifest['input_sha256'],hashlib.sha256(RAW.read_bytes()).hexdigest())
  for r in self.records:
   raw=self.raw[r['raw_speech_start_char']:r['raw_turn_end_char']]
   self.assertEqual(raw,r['source_speech_verbatim'])
   self.assertEqual(hashlib.sha256(raw.encode()).hexdigest(),r['source_speech_sha256'])

 def test_turn_counts_and_speakers(self):
  self.assertEqual(len(self.records),95)
  self.assertEqual(sum(r['dramatic_speaker']=='SOCRATES' for r in self.records),48)
  self.assertEqual(sum(r['dramatic_speaker']=='CRITO' for r in self.records),47)
  self.assertEqual(len({r['turn_id'] for r in self.records}),95)

 def test_corrections_only(self):
  a=(self.out/'crito_jowett_mit_SOURCE_FIDELITY_v0_1.txt').read_text()
  b=(self.out/'crito_jowett_mit_EDITED_REVIEW_v0_1.txt').read_text()
  for old,new,_,_ in PROC.REPAIRS:
   self.assertEqual(a.count(old),1)
   a=a.replace(old,new,1)
  self.assertEqual(a,b)

 def test_no_fabricated_canonical_refs_and_laws_preserved(self):
  self.assertTrue(all(r['canonical_passage_id'] is None and r['stephanus_reference'] is None for r in self.records))
  self.assertEqual([r['turn_id'] for r in self.records if r['contains_embedded_laws_voice']],['crito_t087','crito_t089','crito_t091','crito_t093'])
  self.assertTrue(all(r['dramatic_speaker']=='SOCRATES' for r in self.records if r['contains_embedded_laws_voice']))

 def test_bad_input_fails_closed(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad.txt';p.write_text(self.raw.replace('Socrates. WHY have you come','Socrates. When have you come',1))
   with self.assertRaisesRegex(RuntimeError,'Opening/closing anchors'):
    PROC.process(p,Path(d)/'out')

if __name__=='__main__':unittest.main(verbosity=2)
