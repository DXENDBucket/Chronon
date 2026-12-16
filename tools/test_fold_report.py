from collections import Counter
import csv
from pathlib import Path
from statistics import fmean
import tempfile
import unittest

import fold_report as r

ROOT=r.run.EXP


class FoldTests(unittest.TestCase):
    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"tables"
            r.report(ROOT,dest)
            expected={p.name:p.read_bytes() for p in ROOT.iterdir() if p.suffix in (".csv",".html")}
            self.assertEqual(len(expected),7)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in dest.iterdir()})

    def test_orders(self):
        plans=[r.order(r.run.order(f))[4:] for f in range(8)]
        for n in r.SIZES:
            block=[[a for k,a in p if k==n] for p in plans]
            self.assertTrue(all(sorted(col)==[0,0,1,1,2,2,3,3] for col in zip(*block)))
            edges=Counter((x,y) for row in block for x,y in zip(row,row[1:]))
            self.assertEqual(edges,{(i,j):2 for i in range(4) for j in range(4) if i!=j})

    def test_last_occurrence_and_barrier(self):
        edits=[(1,10),(2,20),(1,30),(3,40),(2,50)]
        self.assertEqual(r.last(edits),[(1,30),(3,40),(2,50)])
        for n in r.SIZES:
            data=[(i%n,i+1) for i in range(480)]
            for a in range(4):
                actual=r.materialization(data,a)
                self.assertEqual(sum(q[2] for q in actual),[0,480,n,2*min(240,n)][a])
                for lo,hi,_,total in actual:
                    wanted=data[40*lo:40*hi]
                    if a!=1:
                        wanted=wanted[-n:]
                    self.assertEqual(total,sum(v for _,v in wanted))

    def test_mailbox(self):
        raw=r.rows(ROOT/"runs/mailbox.csv")
        summary=r.mailbox(raw)
        self.assertEqual([x["pending"] for x in summary if x["distinct"]==40],[480,80,40])
        for k in ("checked","pending","submitted","start"):
            bad=[v.copy() for v in raw]
            bad[-1][k]+=1
            with self.assertRaises(ValueError):
                r.mailbox(bad)

    def test_time_and_queue(self):
        wins=r.rows(ROOT/"windows.csv")
        ticks=r.rows(ROOT/"ticks.csv")
        self.assertEqual(len(wins),192)
        self.assertEqual(len(ticks),2304)
        for f in range(8):
            folder=ROOT/"runs"/str(f)
            original=r.rows(folder/"windows.csv")
            timeline=r.rows(folder/"ticks.csv")
            for w in [x for x in wins if x["fork"]==f]:
                index=w["window"]+4
                src=original[index]
                batches=timeline[index*12:index*12+12]
                clean=[x for x in ticks if x["fork"]==f and x["window"]==index-4]
                self.assertEqual(w["paced"],src["end"]-src["setup"])
                self.assertEqual(w["active"],w["paced"]-sum(b["start"]-b["wait_begin"] for b in batches))
                self.assertEqual(w["barrier"]>0,w["arm"]==3)
                for i,(x,y) in enumerate(zip(clean,batches,strict=True)):
                    self.assertEqual(x["response"],y["ack"]-src["anchor"]-i*r.PERIOD)
                    self.assertEqual(x["prior"],sum(b["ack"]>y["due"] for b in batches[:i]))
                    self.assertEqual(x["response"],x["queue"]+x["work"])

    def test_effects(self):
        table=r.rows(ROOT/"windows.csv")
        with (ROOT/"effects.csv").open() as src:
            effects=list(csv.DictReader(src))
        for row in effects:
            n,a,b=map(int,[row["distinct"],row["ref"],row["trial"]])
            group={(x["fork"],x["arm"]):x[row["metric"]] for x in table if x["distinct"]==n}
            delta=[group[f,b]-group[f,a] for f in range(8)]
            self.assertAlmostEqual(float(row["mean"]),fmean(delta))
            self.assertEqual(int(row["lower"]),sum(x<0 for x in delta))
            omitted=[fmean(delta[:i]+delta[i+1:]) for i in range(8)]
            self.assertAlmostEqual(float(row["omit_min"]),min(omitted))
            self.assertAlmostEqual(float(row["omit_max"]),max(omitted))
