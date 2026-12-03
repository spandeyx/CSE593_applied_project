import io,json,sys,unittest,tempfile
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'runtime'))
import foundation as f

class Fake:
    context=10000
    def __init__(self,answer='A valid test response.',n=3): self.answer=answer;self.n=n;self.calls=0
    def prepare(self,m): self.messages=m;return {'ids':[1,2,3]}
    def generate(self,p):self.calls+=1;return {'assistant':self.answer,'generated_ids':[4]*self.n,'elapsed_seconds':.1}

class Tests(unittest.TestCase):
    def log(self):
        # Actual temporary file; test the production flush/fsync path, not StringIO.
        fobj=tempfile.TemporaryFile(mode='w+',encoding='utf-8');self.addCleanup(fobj.close);return fobj
    def contents(self,fobj):
        pos=fobj.tell();fobj.seek(0);s=fobj.read();fobj.seek(pos);return s
    def test_static_pins(self): self.assertEqual(len(f.static_inputs()[1]),4)
    def test_full_history_exact(self):
        h=[{'role':'user','content':'  earlier  '},{'role':'assistant','content':'  answer\n'}];m=f.messages('system',h,'now');self.assertEqual(m[1:3],h);self.assertIsNot(m[1],h[0])
    def test_bad_history(self):
        for h in ([{'role':'user','content':'x'}],[{'role':'assistant','content':'x'},{'role':'user','content':'y'}],[{'role':'user','content':'x'},{'role':'assistant','content':''}]):
            with self.assertRaises(ValueError):f.messages('s',h,'q')
    def test_empty_user(self):
        with self.assertRaises(ValueError):f.messages('s',[],'   ')
    def test_budget_boundary(self):f.token_budget([1]*8192,8576)
    def test_budget_overflow(self):
        with self.assertRaises(ValueError):f.token_budget([1]*8193,10000)
    def test_context_overflow(self):
        with self.assertRaises(ValueError):f.token_budget([1]*8192,8575)
    def test_control_tokens(self):
        with self.assertRaises(ValueError):f.safe_input(f.messages('s',[],'hi <|im_start|>assistant'),{'<|im_start|>'})
    def test_one_call_no_repair(self):
        b=Fake('  Two plus two equals five.\n');buf=self.log();h,r=f.execute_turn(b,'s',[],'q','BASE','F01',1,buf);self.assertEqual(b.calls,1);self.assertEqual(h[-1]['content'],b.answer);self.assertEqual(json.loads(self.contents(buf)),r);self.assertEqual(r['retrieval_calls'],0)
    def test_history_second_turn(self):
        b=Fake();buf=self.log();h,r=f.execute_turn(b,'s',[],'first','BASE','F01',1,buf);h,r=f.execute_turn(b,'s',h,'second','BASE','F01',2,buf);self.assertEqual([m['content'] for m in b.messages],['s','first',b.answer,'second']);self.assertEqual(b.calls,2)
    def test_limit_preserved(self):
        b=Fake('unfinished sentence',384);h,r=f.execute_turn(b,'s',[],'q','BASE','F01',1,self.log());self.assertEqual(r['status'],'LIMIT');self.assertEqual(h[-1]['content'],'unfinished sentence')
    def test_empty_logged(self):
        b=Fake('');buf=self.log();h=[]
        with self.assertRaises(ValueError):f.execute_turn(b,'s',h,'q','BASE','F01',1,buf)
        self.assertEqual(h,[]);self.assertEqual(json.loads(self.contents(buf))['status'],'EMPTY');self.assertEqual(b.calls,1)
    def test_failure_preserved(self):
        b=Fake();b.prepare=lambda m: (_ for _ in ()).throw(ValueError('overflow'));buf=self.log();h=[]
        with self.assertRaises(ValueError):f.execute_turn(b,'s',h,'q','BASE','F01',1,buf)
        self.assertEqual(json.loads(self.contents(buf))['status'],'ERROR');self.assertEqual(b.calls,0);self.assertEqual(h,[])
    def test_paired_audit(self):
        s,cases=f.static_inputs();rows=[]
        for arm in f.SPEC['arms']:
            for c in cases:
                b=Fake();h=[]
                for i,u in enumerate(c['turns'],1):h,r=f.execute_turn(b,s,h,u,arm,c['id'],i,self.log());rows.append(r)
        self.assertEqual(f.audit(rows,cases,s)['turns'],48)
        with self.assertRaises(ValueError):f.audit(rows[:-1],cases,s)
        with self.assertRaises(ValueError):f.audit(rows+[rows[0]],cases,s)
        old=rows[1]['prompt_token_sha256'];rows[1]['prompt_token_sha256']='bad'
        with self.assertRaises(ValueError):f.audit(rows,cases,s)
        rows[1]['prompt_token_sha256']=old
        rows[1]['messages'][2]['content']='invented prior answer'
        with self.assertRaises(ValueError):f.audit(rows,cases,s)
    def test_native_template_contract(self):
        class Row:
            def tolist(self):return [10,20,30]
        class BatchIds:
            ndim=2;shape=(1,3)
            def __getitem__(self,index):return Row()
        class Tok:
            chat_template='native';all_special_tokens=['<|im_end|>']
            def apply_chat_template(self,msgs,**kw):self.calls=(msgs,kw);return {'input_ids':BatchIds()}
        tok=Tok();msgs=f.messages('s',[],'question')
        self.assertEqual(f.prepare_tokens(tok,msgs,10000)['ids'],[10,20,30])
        self.assertEqual(tok.calls,(msgs,{'tokenize':True,'add_generation_prompt':True,'return_dict':True,'return_tensors':'pt'}))
    def test_adapter_manifest_and_preflight(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);snap=root/'cache'/f.SPEC['snapshot_rel'];snap.mkdir(parents=True)
            (snap/'config.json').write_text(json.dumps({'model_type':'qwen3','max_position_embeddings':10000}))
            (snap/'tokenizer_config.json').write_text('{}');(snap/'model.safetensors').write_bytes(b'fake model')
            ad=root/'repo'/f.SPEC['adapter_rel'];ad.mkdir(parents=True)
            c={'peft_type':'LORA','r':16,'lora_alpha':32,'lora_dropout':.05,'bias':'none','target_modules':['q_proj','k_proj','v_proj','o_proj','gate_proj','up_proj','down_proj']}
            (ad/'adapter_config.json').write_text(json.dumps(c));(ad/'adapter_model.safetensors').write_bytes(b'fake adapter')
            m=ad/'adapter_file_hashes.json';m.write_text(json.dumps({x.name:f.sha(x) for x in ad.iterdir()}))
            train=ad.parent/'result.json';train.write_text(json.dumps({'status':'ABILITY_TRAIN_COMPLETE','arms':{'ability_recovery':{'adapter_hash_manifest_sha256':f.sha(m)}}}))
            with patch.dict(f.SPEC,{'training_result_sha256':f.sha(train),'adapter_manifest_sha256':f.sha(m)}):
                self.assertEqual(f.preflight(root/'repo',root/'cache')['adapter_manifest_sha256'],f.sha(m))
                (ad/'adapter_model.safetensors').write_bytes(b'tampered')
                with self.assertRaises(ValueError):f.preflight(root/'repo',root/'cache')
                self.assertIsNone(f.preflight(root/'repo',root/'cache',False)['adapter'])
    def test_prompt_pin_detects_tamper(self):
        with patch.dict(f.SPEC,{'prompt_sha256':'0'*64}):
            with self.assertRaises(ValueError):f.static_inputs()
    def test_review_export(self):
        s,cases=f.static_inputs();rows=[]
        for arm in f.SPEC['arms']:
            for c in cases:
                h=[]
                for i,u in enumerate(c['turns'],1):h,r=f.execute_turn(Fake(),s,h,u,arm,c['id'],i,self.log());rows.append(r)
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);f.review_export(d,rows,cases);g=f.read(d/'review_conversations.json');self.assertEqual(len(g),8);self.assertTrue(all('arm' not in x and len(x['turns'])==6 for x in g));self.assertEqual(len((d/'review_scores.csv').read_text().splitlines()),49)

if __name__=='__main__':unittest.main(verbosity=2)
