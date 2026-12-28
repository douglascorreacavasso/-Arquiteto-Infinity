import json,subprocess,tempfile,unittest,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from cain_neural import CainNeuralStore
b={"domain":"software","depth":"deep","deadline":35,"workLimit":60,"searchBudget":300,"seed":1234,"specialists":2,"parallel":2,"method":"adaptive"}
def get(b):
 s="const C=require('./ui/cain-infinity-engine.js');console.log(JSON.stringify(C.generate("+json.dumps(b)+").results.map(r=>r.signature)))"
 return json.loads(subprocess.check_output(["node","-e",s],cwd=ROOT))
class TestNeural(unittest.TestCase):
 def test_verified_cold(self):
  with tempfile.TemporaryDirectory() as t:
   store=CainNeuralStore(t,ROOT/"ui");p={"scope":"a"*64,"brief":b,"signatures":get(b)}
   x=store.record(p);self.assertGreaterEqual(x["samples"],2);self.assertEqual(x["neural_score"]["status"],"cold_start");self.assertFalse(x["training"]);self.assertGreaterEqual(x["graph"]["eventos"],20)
   self.assertEqual(CainNeuralStore(t,ROOT/"ui").record(p)["samples"],x["samples"])
   other=store.record({**p,"scope":"b"*64});self.assertEqual(other["samples"],x["samples"])
   a=Path(t)/p["scope"]/"model-ledger.json";z=json.loads(a.read_text());z["snapshot"]["sha"]="0"*64;a.write_text(json.dumps(z))
   with self.assertRaises(ValueError):store.record(p)
 def test_negative(self):
  with tempfile.TemporaryDirectory() as t:
   z=CainNeuralStore(t,ROOT/"ui");p={"scope":"c"*64,"brief":b,"signatures":["f"*64]}
   with self.assertRaises(ValueError):z.record(p)
   with self.assertRaises(ValueError):z.record({**p,"brief":{**b,"domain":"civil"}})
   with self.assertRaises(ValueError):z.record({**p,"brief":{**b,"method":"critical"}})
   self.assertFalse((Path(t)/p["scope"]).exists())
if __name__=="__main__":unittest.main()
