from pathlib import Path
import tempfile
import unittest

import mask56_report as r
from mask56_runs import EXP


class MaskTest(unittest.TestCase):
    def test_mutants(self):
        raw=r.read(EXP/"runs/index56.csv")
        for op,key,value in [("grow","mask",0),("zero","skip",1),("loot","skip",1),
                             ("outside_empty","mask",0),("stale","post_mask",1),
                             ("double","rest",1<<0),("set","taken",0),("failed","refs",0)]:
            rows=raw.copy()
            i=next(i for i,x in enumerate(rows) if x["op"]==op and x["slot"]==0)
            rows[i]=dict(rows[i],**{key:value})
            with self.subTest(op=op,key=key),self.assertRaises(ValueError):
                r.verify(rows,True)

    def test_wrap(self):
        raw=r.read(EXP/"runs/index56.csv")
        t=next(t for t in raw if t["op"]=="double" and t["slot"]==26)
        self.assertEqual(t["rest"],1<<26)
        with self.assertRaises(ValueError):
            r.verify(raw[:-1],True)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            r.report(EXP,out)
            self.assertEqual((out/"summary.csv").read_bytes(),(EXP/"summary.csv").read_bytes())


if __name__=="__main__":
    unittest.main()
