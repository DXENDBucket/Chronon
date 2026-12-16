from collections import Counter
import csv
from pathlib import Path
from statistics import fmean
import tempfile
import unittest

import schedule_report as r

ROOT=r.run.EXP


class ScheduleTests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"tables"
            r.report(ROOT,out)
            expected={p.name:p.read_bytes() for p in ROOT.iterdir() if p.suffix in {".csv",".html"}}
            self.assertEqual(len(expected),6)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in out.iterdir()})

    def test_balance(self):
        designs=[r.order(r.run.order(f))[4:] for f in range(8)]
        for block in ([[s for s,a in plan if a==0] for plan in designs],
                      *([[a for s,a in plan if s==i] for plan in designs] for i in range(4))):
            self.assertTrue(all(sorted(c)==[0,0,1,1,2,2,3,3] for c in zip(*block)))
            edges=Counter((x,y) for seq in block for x,y in zip(seq,seq[1:]))
            self.assertEqual(edges,{(x,y):2 for x in range(4) for y in range(4) if x!=y})

    def test_decisions(self):
        for seq,planned in [("ABCDEFABCDEF",[0,12,11,6]),("AAAAAAAAAAAA",[0,12,0,0]),
                            ("AABBCCDDEEFF",[0,12,5,5]),("ABCDEFGHIJKL",[0,12,11,0])]:
            for arm,count in enumerate(planned):
                offers,_=r.expected(seq,arm)
                self.assertEqual(len(offers),count)
                for i in range(1,len(seq)+1):
                    prefix,_=r.expected(seq[:i],arm)
                    self.assertEqual(prefix,{k:v for k,v in offers.items() if v<=i})

    def test_reject_stale(self):
        keys=[[1],[1]]
        ticks=[dict(forced=1),dict(forced=4)]
        events=[dict(slot=1,version=v,offered=v,begin=3*v-1,end=3*v,outcome=out) for v,out in ((1,3),(2,4))]
        self.assertEqual(r.work(keys,1,events,ticks,7)["stale"],1)
        for i,k,value in [(0,"version",2),(0,"offered",2),(0,"outcome",4),(1,"outcome",3),(1,"end",8),
                          (0,"begin",0),(1,"slot",2),(1,"begin",2)]:
            bad=[x.copy() for x in events]
            bad[i][k]=value
            with self.assertRaises(ValueError):
                r.work(keys,1,bad,ticks,7)

    def test_accounting(self):
        table=r.rows(ROOT/"windows.csv")
        self.assertEqual(len(table),128)
        for f in range(8):
            folder=ROOT/"runs"/str(f)
            raw=r.rows(folder/"windows.csv")
            ticks=r.rows(folder/"ticks.csv")
            for x in [q for q in table if q["fork"]==f]:
                i=x["window"]+4
                total=r.SIZES[x["scenario"]]
                group=ticks[i*12:i*12+12]
                self.assertEqual(x["elapsed"],raw[i]["end"]-raw[i]["setup"])
                self.assertEqual(x["tail"],raw[i]["end"]-group[-1]["ack"])
                self.assertEqual(x["miss"],sum(y["ack"]>y["due"]+r.PERIOD for y in group))
                self.assertEqual(x["attempts"],sum(x[k] for k in ("refused","cancelled","stale","hits")))
                self.assertEqual(x["fallback"]+x["hits"],total)
                self.assertEqual(x["compressions"],total+x["stale"])
                self.assertLessEqual(x["wasted"],x["worker"])
                self.assertLessEqual(x["worker"],x["elapsed"])
                self.assertLessEqual(x["high_jobs"],64)
                self.assertLessEqual(x["high_slots"],256)
                self.assertLessEqual(x["high_bytes"],16*1024**2)

    def test_pairs(self):
        with (ROOT/"effects.csv").open() as src:
            effects=list(csv.DictReader(src))
        table=r.rows(ROOT/"windows.csv")
        for row in effects:
            s=r.SCENES.index(row["scene"])
            a,b=r.ARMS.index(row["ref"]),r.ARMS.index(row["trial"])
            index={(x["fork"],x["arm"]):x[row["metric"]] for x in table if x["scenario"]==s}
            d=[index[f,b]-index[f,a] for f in range(8)]
            omitted=[fmean(d[:i]+d[i+1:]) for i in range(8)]
            self.assertAlmostEqual(float(row["mean"]),fmean(d))
            self.assertEqual(int(row["lower"]),sum(v<0 for v in d))
            self.assertAlmostEqual(float(row["omit_min"]),min(omitted))
            self.assertAlmostEqual(float(row["omit_max"]),max(omitted))
