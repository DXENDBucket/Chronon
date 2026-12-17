from pathlib import Path
import tempfile
import unittest

import bits57_report as r
from bits57_runs import EXP


class BitsTest(unittest.TestCase):
    def test_permutations(self):
        expected=(1<<27)-1
        for order in range(3):
            rows=[t for t in r.predict("bits57") if t["order"]==order and t["op"]=="write"]
            self.assertEqual(sorted(t["slot"] for t in rows),list(range(27)))
            self.assertEqual(rows[-1]["refs"],expected)
        rows=list(r.predict("bits57"))
        self.assertTrue(all(t["reads"]==t["depth"] for t in rows if t["op"] in ("empty","high")))
        self.assertTrue(all(t["reads"]==1 for t in rows if t["op"]=="low"))

    def test_fail_closed(self):
        raw=r.read(EXP/"runs/bits57.csv")
        for op,key in [("low","skips"),("high","commits"),("empty","sim"),("write","post_refs"),
                       ("new","reads"),("high_empty","reads"),("reset","post_stock")]:
            rows=raw.copy()
            i=next(i for i,t in enumerate(rows) if t["op"]==op)
            rows[i]=dict(rows[i],**{key:rows[i][key]^1})
            with self.subTest(op=op),self.assertRaises(ValueError):
                r.verify("bits57",rows)
        mat=r.read(EXP/"runs/cases57.csv")
        next(t for t in mat if t["op"]=="zero")["skip"]=0
        with self.assertRaises(ValueError):
            r.coverage(mat)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            r.report(EXP,out)
            for name in ("summary.csv","depth.csv"):
                self.assertEqual((out/name).read_bytes(),(EXP/name).read_bytes())


if __name__=="__main__":
    unittest.main()
