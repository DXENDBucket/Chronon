import tempfile
import unittest
from pathlib import Path
import subset223_report as r

PATH=r.d.EXP/"runs"


class Subset(unittest.TestCase):
    def test_partition(self):
        for j in ("0VN","0VT"):
            (_,_,stock,_,cover),trace=r.one(PATH,j)
            self.assertEqual(stock["physical"],40960)
            self.assertGreater(sum(s["skipped"] for s in trace),0)
            if j=="0VT": self.assertGreater(sum(s["builds"] for s in trace),0)
            for k in ("verified","skipped","selected","examined","visible","queries","ticking"):
                with self.subTest(k=k):
                    original=trace[71][k]
                    trace[71][k]=10**8
                    with self.assertRaises(ValueError):
                        r.validate(trace,cover,True)
                    trace[71][k]=original

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            r.report(PATH.parent,target)
            for f in target.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(PATH.parent/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
