import tempfile
import unittest
from pathlib import Path
import scan220_report as r

PATH=r.d.EXP/"runs"


class Scan(unittest.TestCase):
    def test_order_and_limits(self):
        (rows,loop,stock,_,cover),scan=r.one(PATH,"0VT")
        self.assertGreater(sum(s["builds"] for s in scan),0)
        self.assertGreater(sum(s["verified_scan"] for s in scan),0)
        self.assertEqual(stock["physical"],40960)
        for k in ("verified_tick","verified_scan","timed","saved","checks","denied","budget","copied"):
            with self.subTest(k=k):
                saved=scan[85][k]
                scan[85][k]=10**8
                with self.assertRaises(ValueError):
                    r.validate(scan,cover,loop,True)
                scan[85][k]=saved

    def test_quiet_pair(self):
        for j in ("0AU","0BU"):
            (_,_,stock,_,cover),scan=r.one(PATH,j)
            self.assertEqual(stock["physical"],40960)
            self.assertEqual((cover,scan),([],[]))

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            r.report(PATH.parent,target)
            for f in target.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(PATH.parent/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
