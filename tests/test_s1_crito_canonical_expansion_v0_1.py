"""Offline regression tests for Crito versioned source integration. No model execution."""
from __future__ import annotations
import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
SCRIPT=REPO/'src/corpus_structure/s1_crito_canonical_expansion_v0_1.py'
spec=importlib.util.spec_from_file_location('crito_test_module',SCRIPT)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
class DummyBatcher:
    TOKENIZER_MODEL='Qwen/Qwen3-4B-Base'
    TOKENIZER_REVISION='906bfd4b4dc7f14ee4320094d8b41684abff8539'
class DummyTokenizer:
    def encode(self,text,add_special_tokens=False):
        assert add_special_tokens is False
        return [1]*len(text.split())

class Tests(unittest.TestCase):
    def test_id_source_and_text_hash(self):
        with tempfile.TemporaryDirectory() as d:
            repo=Path(d)
            path=repo/mod.SOURCE_REL;path.parent.mkdir(parents=True)
            path.write_text('SOCRATES: A question.\n\nCRITO: An answer.\n\n\'The Laws speak.\'\n',encoding='utf-8')
            class FakeSeg:
                @staticmethod
                def split_paragraphs(t):return [x.strip() for x in t.strip().split('\n\n')]
            items=mod.make_passages(repo,FakeSeg)
            self.assertEqual([p['passage_id'] for p in items],[mod.SOURCE_ID+f'__p{i:05d}' for i in range(1,4)])
            self.assertEqual([p['text'] for p in items],['SOCRATES: A question.','CRITO: An answer.',"'The Laws speak.'"])
            for p in items:self.assertEqual(p['text_sha256'],hashlib.sha256(p['text'].encode()).hexdigest())
            self.assertEqual([p['theme_status'] for p in items],['UNREVIEWED']*3)
    def test_exact_batch_contract_and_source_order(self):
        texts=['SOCRATES: Foo','CRITO: Bar','The Laws speak']
        passages=[{'passage_id':mod.SOURCE_ID+f'__p{i:05d}', 'paragraph_index':i,
           'text':t,'text_sha256':hashlib.sha256(t.encode()).hexdigest()} for i,t in enumerate(texts,1)]
        packed=mod.pack_passages(passages,DummyTokenizer(),DummyBatcher)
        self.assertEqual(len(packed),1)
        b=packed[0]
        self.assertEqual(b['passage_count'],3)
        self.assertEqual(b['batch_id'],mod.SOURCE_ID+'__theme_batch_001')
        self.assertEqual(b['semantic_status'],'UNREVIEWED')
        self.assertEqual(b['tokenizer_revision'],DummyBatcher.TOKENIZER_REVISION)
        joined='\n\n'.join(f"{p['passage_id']}\n{p['text']}" for p in b['passages'])
        self.assertEqual(b['batch_sha256'],mod.hash_bytes(joined.encode()))
        self.assertEqual([p['passage_id'] for p in b['passages']],[p['passage_id'] for p in passages])
        self.assertEqual(set(b['passages'][0]), {'passage_id','paragraph_index','text','text_sha256','source_token_count'})
    def test_strict_token_ceiling(self):
        p={'passage_id':'p','paragraph_index':1,'text':'hello '*8001,'text_sha256':'x'}
        with self.assertRaisesRegex(ValueError,'Oversize'):
            mod.pack_passages([p],DummyTokenizer(),DummyBatcher)
    def test_snapshot_refuses_changes_and_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'out.jsonl'
            old=b'{"frozen":1}\n'
            new=b'{"source":"Crito"}\n'
            self.assertEqual(mod.write_new(f,old+new),'CREATED')
            self.assertEqual(mod.write_new(f,old+new),'UNCHANGED_IDENTICAL')
            self.assertTrue(f.read_bytes().startswith(old))
            with self.assertRaises(FileExistsError):mod.write_new(f,old+b'different')
            self.assertEqual(f.read_bytes(),old+new)
    def test_expansion_metadata_and_old_pins(self):
        self.assertEqual(mod.OLD_HASH,'1b59db1714c050cd121023e80cda6dca2a2d5d83978c84a79484f2dc67430021')
        self.assertEqual(mod.SOURCE_HASH,'4bfe860a921312773e382ef567f481210e38cf52303bfb3c64dd0fda0c8d6386')
        self.assertNotEqual(mod.OLD_REL,mod.NEW_REL)
        self.assertNotEqual(mod.OLD_INDEX_REL,mod.INDEX_REL)
        self.assertTrue(mod.INDEX_REL.startswith('results/s1/crito_expansion_v0_1/'))

if __name__=='__main__':unittest.main()
