from collections import Counter
import csv
from pathlib import Path
import tempfile
import unittest

import observer44_report as r

EXP=r.host.EXP
ROOT=EXP/"runs"


class Observer44Tests(unittest.TestCase):
    def test_rotation(self):
        matrix=[]
        for f in r.MATCH:
            matrix.append([obs for j,obs in r.host.PLAN if j==f])
        for position in zip(*matrix):
            self.assertEqual(set(position),set(r.OBS))
        for m in range(6):
            orders=[[a for t,k,a,row in r.old.schedule(f) if row==0 and t>=100 and k==m]
                    for f in range(6)]
            self.assertEqual(len(set(map(tuple,orders))),6)
            for position in zip(*(orders[f] for f in r.MATCH)):
                self.assertEqual(set(position),{0,1,2})
        self.assertEqual(Counter(k for _,k in r.host.PLAN),{"jfr":6,"bare":3,"light":3})

    def test_obligation(self):
        rows=r.read(ROOT/"light-0/ticks.csv")
        for arm in (1,2):
            s=next(v for v in rows if v["arm"]==arm and v["mode"]==4 and v["row"]==1)
            self.assertEqual(s["payload"],1)
            self.assertEqual(s["hit"],r.FULL-1)
            r.check_mask(s,0)
            for changes in [dict(payload=2),dict(overlap=2),dict(hit=0),dict(stored=1),dict(done=0),
                            dict(bytes=0),dict(header=s["header"]&~1),dict(last=s["wait_end"]+1)]:
                with self.subTest(arm=arm,changes=changes),self.assertRaises(ValueError):
                    r.check_mask({**s,**changes},0)
            if arm==1:
                with self.assertRaisesRegex(ValueError,"header"):
                    r.check_mask(dict(s,header=1),0)

    def test_no_measurement_is_missing(self):
        rows=r.clock(ROOT/"bare-0",0,"bare")
        self.assertEqual(r.metrics(rows)["save_ms"],"")
        self.assertNotIn("wait1_ms",r.metrics(rows))
        with tempfile.TemporaryDirectory() as tmp:
            bad=r.read(ROOT/"bare-0/ticks.csv")
            bad[0]["bytes"]=10
            r.save(Path(tmp),"ticks",bad)
            with self.assertRaisesRegex(ValueError,"bare instrumentation"):
                r.clock(Path(tmp),0,"bare")

    def test_order_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows=r.read(ROOT/"light-0/ticks.csv")
            rows[0]["high"],rows[0]["low"]=rows[0]["low"],rows[0]["high"]
            r.save(Path(tmp),"ticks",rows)
            with self.assertRaisesRegex(ValueError,"submission order"):
                r.clock(Path(tmp),0,"light")

    def test_concurrent_intervals(self):
        self.assertEqual(r.union_ns([]),0)
        self.assertEqual(r.union_ns([(20,40),(0,10),(4,7),(6,15),(35,45)]),40)
        ts=r.clock(ROOT/"jfr-0",0,"jfr")
        jr=r.recording(ROOT/"jfr-0",0,ts)
        self.assertEqual(len(jr),468)
        self.assertEqual(sum(e["checked_sync"] for e in jr),132)
        for e in jr:
            self.assertLessEqual(e["union_ms"],e["span_ms"])
            self.assertLessEqual(e["uncategorized_force_ms"],e["all_forces_ms"])
            self.assertLessEqual(e["longest_uncategorized_force_ms"],e["uncategorized_force_ms"])
            self.assertLessEqual(e["level_write_ms"],e["other_files_ms"])
            self.assertAlmostEqual(e["union_ms"]+e["remaining_ms"],e["span_ms"],places=5)
        next(s for s in ts if s["forces"])["bytes"]+=1
        with self.assertRaisesRegex(ValueError,"JFR vs channel"):
            r.recording(ROOT/"jfr-0",0,ts)

    def test_match_and_direction(self):
        fake=[]
        for f in range(6):
            for obs in r.OBS if f in r.MATCH else ("jfr",):
                for a,v in enumerate({"bare":[30,31,28],"light":[34,29,24],"jfr":[35,31,27]}[obs]):
                    fake.append(dict(observer=obs,fork=f,mode=4,arm=a,start=200+25*a,mean_ms=v,
                           cpu_ms=v,alloc_B=v,window_ms=12*v,p50_ms=v,p95_ms=v,wait1_ms=v,completed_ms=v))
        pairs,effects=r.comparisons(fake)
        costs,sensitivity=r.observers(fake,pairs)
        p=next(s for s in sensitivity if s["arm"]==2)
        self.assertEqual((p["placebo_ms"],p["light_ms"],p["light_net_ms"],p["jfr_shift_ms"]),(2,10,8,-2))
        self.assertEqual(costs[0]["light_minus_bare_ms"],4)
        self.assertEqual(costs[0]["jfr_minus_light_ms"],1)
        self.assertEqual(next(e["wins"] for e in effects if e["observer"]=="jfr"),6)
        fake[0]["start"]+=25
        with self.assertRaisesRegex(ValueError,"observer positions"):
            r.observers(fake,pairs)

    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"tables"
            r.report(EXP,out)
            expected={p.name:p.read_bytes() for p in EXP.iterdir() if p.suffix in {".csv",".html"}}
            self.assertEqual(len(expected),10)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in out.iterdir()})
            with (out/"images.csv").open() as f:
                images=list(csv.DictReader(f))
            self.assertEqual(len(images),216)
            with (out/"summary.csv").open() as f:
                summary=[s for s in csv.DictReader(f) if s["part"]=="active" and int(s["mode"])>=0]
            self.assertEqual(len(summary),54)
            for s in summary:
                self.assertEqual(int(s["n"]),72 if s["observer"]=="jfr" else 36)
                if s["observer"]=="bare":
                    self.assertEqual(s["done"],"")
                else:
                    self.assertEqual(int(s["done"]),20*int(s["n"]))
