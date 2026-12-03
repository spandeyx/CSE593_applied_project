"""Offline synthetic trace contract tests; they do not certify a live Qwen session."""
import importlib.util
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'src/evaluation/s1_crito_expansion_audit_v0_1.py'
spec=importlib.util.spec_from_file_location('crito_expansion_audit',P)
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)

class Tests(unittest.TestCase):
    def build_fixture(self,root,invalid=False):
        path=root/audit.expansion.INDEX_REL
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text('{"mock_index":true}',encoding='utf-8')
        txt='SOCRATES: The just course is the one supported by reason.'
        pid=audit.expansion.SOURCE_ID+'__p00037'
        speaker={'status':'EXPLICIT_PASSAGE_LABEL','label':'SOCRATES'}
        doc={'passage_id':pid,'source_id':audit.expansion.SOURCE_ID,'work':'Crito','text':txt,
             'text_sha256':hashlib.sha256(txt.encode()).hexdigest(),'explicit_speaker':speaker}
        idx={'input_file_sha256':'fake-but-consistent-expansion-sha','documents':[doc]}
        header={'event':'s1_session_start','configuration':{'retriever':audit.MODE,
            'corpus_expansion_version':audit.expansion.VERSION},
            'corpus_expansion_version':audit.expansion.VERSION,
            'canonical_input_sha256':idx['input_file_sha256'],
            'canonical_index_sha256':audit.sha(path)}
        hit={'passage_id':pid,'source_id':audit.expansion.SOURCE_ID,'work':'Crito',
             'text_sha256':doc['text_sha256'],'start_char':0,'end_char':len(txt),
             'excerpt':txt if not invalid else 'mismatched excerpt','speaker':speaker}
        turn={'event':'turn','turn_index':1,'retriever':audit.MODE,'crossencoder_called':False,
            'bm25_pool_top4_passage_ids':[pid],'bm25_candidate_pool_passage_ids':[pid],
            'retrieved_passages':[hit],'accepted_answer':'We must reason about justice. [E1]',
            'verified_citation_indices':[1],'citation_validation':'PASS_MECHANICAL_CITATION_CHECKS_ONLY'}
        trace=root/'trace.jsonl';trace.write_text(json.dumps(header)+'\n'+json.dumps(turn)+'\n')
        return idx,trace
    def test_synthetic_valid_trace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);idx,trace=self.build_fixture(root)
            with patch.object(audit.expansion,'load_versioned_index',return_value=idx):
                report,review=audit.audit_trace(root,trace)
            self.assertEqual(report['status'],'PASS_MECHANICAL__HUMAN_CLAIM_REVIEW_PENDING')
            self.assertEqual(report['passages_checked'],1)
            self.assertEqual(len(review),1)
            self.assertEqual(review[0]['speaker_attribution_YES_NO_UNCLEAR'],'')
    def test_tampered_excerpt_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);idx,trace=self.build_fixture(root,invalid=True)
            with patch.object(audit.expansion,'load_versioned_index',return_value=idx):
                report,_=audit.audit_trace(root,trace)
            self.assertEqual(report['status'],'BLOCKED')
            self.assertTrue(any('source' in x for x in report['problems']))
if __name__=='__main__':unittest.main()
