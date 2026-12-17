import json
from pathlib import Path
import tempfile
import unittest

import scale59_runs as s
import scale59_report as r


class ScaleTest(unittest.TestCase):
    def test_threshold(self):
        budget=40*r.BUDGET
        self.assertEqual(r.classify([budget]*3,0,0),"within")
        self.assertEqual(r.classify([budget+1]*3,0,3),"behind")
        self.assertEqual(r.classify([budget+1]*3,2,2),"mixed")
        self.assertEqual(r.classify([budget+1,budget-1,budget],0,0),"mixed")
        due,peak=r.debt([{"wall_ns":n} for n in [r.BUDGET+10,r.BUDGET-3,r.BUDGET-8]],0)
        self.assertEqual((due,peak),(0,10))
        with self.assertRaises(ValueError):
            r.classify([budget+1]*2,0,1)

    def test_layout(self):
        positions=set()
        for i in range(max(s.SIZES)):
            x,y,z=i%32*2,5+i//1024*5,i//32%32*2
            for u,v,w in ((x,y-1,z),(x,y,z),(x,y+1,z),(x,y+2,z),(x+1,y,z)):
                self.assertTrue(0<=u<64 and 0<=w<64 and 0<=v<320)
                positions.add((u,v,w))
        self.assertEqual(len(positions),5*max(s.SIZES))
        self.assertEqual(s.order(1),((31+5)*31+5))

    def test_alignment(self):
        path=s.EXP/"runs"
        j=s.JOBS[0]
        rows=s.h.host.records(path/(j+".csv.gz"))
        sample=list(s.annotated(rows,s.plan(j)))
        p=r.pressure(path/(j+"-pressure.csv"))
        for k,v in [("tick",0),("size",0),("step",184),("free_B",-1),("ns",1),("gc_ms",-1)]:
            with self.subTest(k=k),self.assertRaises(ValueError):
                r.interval(sample[:64],dict(p[0],**{k:v}))
        rows[-1]["order"]+=1
        with self.assertRaises(ValueError):
            s.validate(rows,j)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            r.report(s.EXP,out)
            self.assertEqual(len(list(out.iterdir())),5)
            for path in out.iterdir():
                self.assertEqual(path.read_bytes(),(s.EXP/path.name).read_bytes(),path.name)


if __name__=="__main__":
    unittest.main()
