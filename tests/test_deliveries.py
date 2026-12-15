import hashlib, json, tempfile, unittest, zipfile
from pathlib import Path
from engine import Engine
from deliveries import create_delivery

class Fixture:
    models={'ollama':'test'}
    def __init__(self): self.calls=0; self.verdict=True
    def available(self,p): return p=='ollama'
    def call(self,p,system,prompt):
        self.calls+=1
        if 'Responda somente JSON' in system:
            return json.dumps(dict(accepted=self.verdict,reason='Parecer',next='Próximo',summary='Resumo'))
        return 'Contribuição '+str(self.calls)+' <script>alert(1)</script>'

class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name); self.fake=Fixture()
        self.e=Engine(self.root/'data.db',self.fake)
    def tearDown(self):
        self.e.closed=True; self.e.pool.shutdown(wait=True); self.tmp.cleanup()
    def test_partial_and_final_integrity(self):
        p=self.e.create('X','Objetivo <privado>',2)
        self.assertTrue(self.e.cycle(p))
        calls=self.fake.calls
        result=create_delivery(self.e,p,self.root/'out')
        self.assertEqual(self.fake.calls,calls)
        self.assertFalse(result['target_reached'])
        with zipfile.ZipFile(result['path']) as z:
            self.assertIsNone(z.testzip())
            manifest=json.loads(z.read('manifesto.json'))
            self.assertEqual(manifest['accepted_cycles'],1)
            for name,meta in manifest['files'].items():
                self.assertEqual(hashlib.sha256(z.read(name)).hexdigest(),meta['sha256'])
            page=z.read('entrega.html').decode()
            self.assertIn('&lt;script&gt;',page)
            self.assertNotIn('<script>',page)
            self.assertIn('Entrega parcial',page)
        self.assertTrue(self.e.cycle(p))
        final=create_delivery(self.e,p,self.root/'out')
        self.assertTrue(final['target_reached'])
        self.assertNotEqual(result['path'],final['path'])
        self.assertTrue(Path(result['path']).exists())
        self.assertEqual(hashlib.sha256(Path(final['path']).read_bytes()).hexdigest(),final['sha256'])
    def test_empty_or_rejected_cannot_export(self):
        p=self.e.create('X','Y',1)
        with self.assertRaises(ValueError): create_delivery(self.e,p,self.root/'out')
        self.fake.verdict=False; self.assertFalse(self.e.cycle(p))
        with self.assertRaises(ValueError): create_delivery(self.e,p,self.root/'out')
        self.assertEqual(list((self.root/'out').glob('*.zip')),[])
    def test_tamper_detection_and_cleanup(self):
        p=self.e.create('X','Y',1); self.assertTrue(self.e.cycle(p))
        with self.e.db() as c: c.execute("UPDATE messages SET content='alterado' WHERE project=? AND role='Especialista'",(p,))
        with self.assertRaisesRegex(ValueError,'Hash'): create_delivery(self.e,p,self.root/'out')
        self.assertEqual(list((self.root/'out').iterdir()),[])
    def test_extra_agents_and_project_isolation(self):
        p=self.e.create('X','Y',1,team='software'); q=self.e.create('SEGREDO','OUTRO PROJETO',1)
        self.assertTrue(self.e.cycle(p)); self.assertTrue(self.e.cycle(q))
        result=create_delivery(self.e,p,self.root/'out')
        with zipfile.ZipFile(result['path']) as z:
            rows=[json.loads(line) for line in z.read('ciclos.jsonl').splitlines()]
            self.assertEqual(len(rows),1)
            self.assertEqual(len(rows[0]['messages']),5)
            self.assertNotIn(b'SEGREDO',z.read('entrega.html'))
    def test_counter_mismatch(self):
        p=self.e.create('X','Y',2); self.assertTrue(self.e.cycle(p))
        with self.e.db() as c: c.execute('UPDATE projects SET done=2 WHERE id=?',(p,))
        with self.assertRaisesRegex(ValueError,'Contador'): create_delivery(self.e,p,self.root/'out')

    def test_eight_accepted_cycles_then_invalid_review_exports(self):
        p=self.e.create('X','Y',50,team='software')
        for _ in range(8): self.assertTrue(self.e.cycle(p))
        original=self.fake.call
        def broken(provider,system,prompt):
            if 'Responda somente JSON' in system: return '{"accepted":'
            return original(provider,system,prompt)
        self.fake.call=broken
        self.assertFalse(self.e.cycle(p))
        self.assertEqual(self.e.detail(p)['project']['done'],8)
        report=self.e.export(p)
        self.assertIn('8/50',report)
        self.assertIn('Ciclo 9 |',report)
        self.assertIn('Parecer inválido',report)
        result=create_delivery(self.e,p,self.root/'out')
        self.assertEqual(result['accepted_cycles'],8)
        self.assertFalse(result['target_reached'])
        with zipfile.ZipFile(result['path']) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.read('ciclos.jsonl').splitlines()),8)
