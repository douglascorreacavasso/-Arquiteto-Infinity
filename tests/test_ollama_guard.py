import os, sys, tempfile, subprocess, time, unittest
from pathlib import Path
root=Path(__file__).resolve().parent
module_dir=root/'bat' if (root/'bat'/'ollama_guard.py').exists() else root.parent
sys.path.insert(0,str(module_dir))
from ollama_guard import generation_slot, OllamaBusy

class SharedGateTests(unittest.TestCase):
    def test_cross_process_exclusion_and_release(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.lock'
            code="import sys; from ollama_guard import generation_slot,OllamaBusy;\ntry:\n with generation_slot(.15,sys.argv[1]): print('acquired')\nexcept OllamaBusy: print('busy')"
            def child():
                return subprocess.run([sys.executable,'-c',code,str(path)],capture_output=True,text=True,check=True,timeout=15,env={**os.environ,'PYTHONPATH':str(module_dir)}).stdout.strip()
            with generation_slot(1,path):
                self.assertEqual(child(),'busy')
            self.assertEqual(child(),'acquired')
    def test_release_on_exception(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.lock'
            with self.assertRaises(ValueError):
                with generation_slot(1,path): raise ValueError('fixture')
            with generation_slot(.1,path) as waited: self.assertGreaterEqual(waited,0)
    def test_expired_wait_does_not_enter(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.lock'
            with generation_slot(1,path):
                with self.assertRaises(OllamaBusy):
                    with generation_slot(0,path): self.fail('entered occupied slot')

if __name__=='__main__': unittest.main()
