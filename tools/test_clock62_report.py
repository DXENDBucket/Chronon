import json
import unittest

import clock62_report as r
from clock62_runs import EXP, JOBS, h
from test_cross61_report import rebuild


class PlacementTest(unittest.TestCase):
    def test_endpoints(self):
        path=EXP/"runs"
        meta=json.loads((path/"manifest.json").read_text())
        job=JOBS[0]
        raw=h.host.records(path/(job+".csv.gz"))
        cpu=r.measurements(path/(job+"-cpu.csv.gz"))
        i=next(i for i,t in enumerate(cpu) if t["mode"]=="H")
        forbidden=next(i for i in range(63) if 1<<i & meta["masks"]["L"])
        for field,value in [("first",forbidden),("last",-1),("mode","U"),("tick",1),("cycles",-1)]:
            bad=cpu.copy()
            bad[i]=dict(bad[i],**{field:value})
            with self.subTest(field=field),self.assertRaises(ValueError):
                list(r.join(job,raw,bad,meta))
        meta["original"][job]=meta["masks"]["L"]
        with self.assertRaises(ValueError):
            list(r.join(job,raw,cpu,meta))

    def test_h_counts(self):
        for rows,gauges in r.read(EXP).values():
            for k in "QC":
                items=[t["cpu"] for t in rows if t["arm"]==k and t["t"]>=0]
                self.assertEqual(len(items),64)
                self.assertTrue(all(t["on_h"] and t["mode"]=="H" for t in items))

    def test_interaction(self):
        table=[dict(phase=p,job=j,arm=k,mean_us=value) for p in r.PHASES for j in JOBS
               for k,value in zip("PQBC",[100,60,65,50])]
        self.assertEqual([t["avg_us"] for t in r.effects(table) if t["phase"]=="all"],[40,15,35,10,25])

    def test_rebuild(self):
        rebuild(r.report,EXP,7,self)


if __name__=="__main__":
    unittest.main()
