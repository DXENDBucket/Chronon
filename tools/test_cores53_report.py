from collections import Counter
import copy
import json
from pathlib import Path
import tempfile
import unittest

import cores53_runs as c
import cores53_report as r


class CoresTest(unittest.TestCase):
    def test_treatments(self):
        for version in "AB":
            rows=[c.schedule(job) for job in c.JOBS if job[-2]==version]
            self.assertEqual(len(rows),3)
            for s in rows:
                self.assertEqual(len(s),544)
                self.assertEqual(s[:288],"U"*288)
                self.assertEqual(s[384:448],"U"*64)
            for start in (288,448):
                for i in range(96):
                    self.assertEqual({s[start+i] for s in rows},set("UHL"))
                for s in rows:
                    self.assertEqual(Counter(s[start:start+96]),{"U":32,"L":32,"H":32})

    def test_mask_selection(self):
        rows=[dict(cpu=i,eff=g,llc=0,flags=0,group=0) for i,g in enumerate([0,0,1,1,1])]
        rows[4]["flags"]=2
        rows[1]["llc"]=1
        self.assertEqual(c.masks(rows),dict(H=12,L=1))
        with self.assertRaises(ValueError):
            c.masks(rows[:2])
        with self.assertRaises(ValueError):
            c.masks([*rows,rows[0]])

    def test_cpu_contract(self):
        root=c.EXP/"runs"
        meta=json.loads((root/"manifest.json").read_text())
        job=c.JOBS[0]
        rows=c.host.records(root/(job+".csv.gz"))
        sample=r.measurements(root/(job+"-cpu.csv.gz"))
        i=next(i for i,v in enumerate(sample) if v["mode"]=="H")
        forbidden=next(int(t["cpu"]) for t in meta["cpus"] if meta["masks"]["L"]&(1<<t["cpu"]))
        for k,v in [("mode","L"),("first",forbidden),("last",forbidden),("tick",0),("cycles",-1)]:
            damaged=sample.copy()
            damaged[i]=dict(sample[i],**{k:v})
            with self.subTest(field=k),self.assertRaises(ValueError):
                list(r.join(job,rows,damaged,meta))
        bad=copy.deepcopy(meta)
        bad["original"][job]=meta["masks"]["L"]
        with self.assertRaises(ValueError):
            list(r.join(job,rows,sample,bad))

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            r.report(c.EXP,out)
            self.assertEqual(len(list(out.iterdir())),8)
            for f in out.iterdir():
                self.assertEqual(f.read_bytes(),(c.EXP/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
