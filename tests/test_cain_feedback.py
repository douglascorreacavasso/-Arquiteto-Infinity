from pathlib import Path
import tempfile,json,unittest
from cain_feedback import CainFeedbackStore
class CainFeedbackTests(unittest.TestCase):
    def test_isolation_and_no_read_write(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'separate'/'memory.json';s=CainFeedbackStore(p);a='a'*64;b='b'*64;sig='c'*64
            self.assertEqual(s.list(a),[]);self.assertFalse(p.exists());s.record(a,sig,'useful');self.assertEqual(s.list(b),[]);self.assertEqual(CainFeedbackStore(p).list(a),[{'signature':sig,'verdict':'useful'}]);s.record(a,sig,'not_useful');self.assertEqual(len(s.list(a)),1);self.assertEqual(s.list(a)[0]['verdict'],'not_useful')
    def test_strict_and_bounded(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'memory.json';s=CainFeedbackStore(p);self.assertRaises(ValueError,s.record,'../x','a'*64,'useful');self.assertRaises(ValueError,s.record,'b'*64,'c'*64,'unknown');self.assertFalse(p.exists());
            for i in range(30):s.record('a'*64,f'{i:064x}','useful')
            self.assertEqual(len(s.list('a'*64)),24)
    def test_corruption_not_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'memory.json';p.write_text('not JSON');s=CainFeedbackStore(p);self.assertRaises(ValueError,s.record,'a'*64,'b'*64,'useful');self.assertEqual(p.read_text(),'not JSON')
if __name__=='__main__':unittest.main()
