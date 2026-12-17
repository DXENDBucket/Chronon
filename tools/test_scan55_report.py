import json
from pathlib import Path
import tempfile
import unittest

import scan55_runs as s
import scan55_report as r


class ScanTest(unittest.TestCase):
    def test_pattern(self):
        for j in s.JOBS:
            labels=s.script(j)
            self.assertEqual(len(labels),770)
            start=0
            for phase,n,warm,length in s.plan(j):
                sub=labels[start+warm:start+warm+128]
                for key in "01":
                    ix=[i for i,v in enumerate(sub) if v==key]
                    self.assertEqual((len(ix),sum(ix)),(64,4064))
                    self.assertEqual(sorted(i%16 for i in ix),sorted(list(range(16))*4))
                start+=length
        for i in range(770):
            self.assertEqual(sum(int(s.script(j)[i]) for j in s.JOBS),4)

    def test_rule(self):
        p=[0,1,-3,0]
        for x,flag in [([3]*4,0),([8,8,0,-1],0),([8,8,1,-1],1),([4]*4,1)]:
            self.assertEqual(r.decision(p,x)["signal"],flag)
        with self.assertRaises(ValueError):
            r.decision(p,[10]*3)

    def test_mask_and_switch(self):
        runs=s.EXP/"runs"
        meta=json.loads((runs/"manifest.json").read_text())
        j=s.JOBS[0]
        raw=s.h.host.records(runs/(j+".csv.gz"))
        detail=r.measurements(runs/(j+"-cpu.csv.gz"))
        for k,v in [("tick",0),("gate",2),("mode","U"),("last",-1),("first",63),("cycles",-1)]:
            bad=detail.copy()
            bad[16]=dict(bad[16],**{k:v})
            with self.subTest(k=k),self.assertRaises(ValueError):
                list(r.join(j,raw,bad,meta,s.script(j),"H"*len(raw)))
        raw[-1]["made"]=0
        with self.assertRaises(ValueError):
            s.validate(raw,j)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            r.report(s.EXP,out)
            self.assertEqual(len(list(out.iterdir())),6)
            for f in out.iterdir():
                self.assertEqual(f.read_bytes(),(s.EXP/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
