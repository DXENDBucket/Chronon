import copy
import csv
import json
from pathlib import Path
import tempfile
import unittest

import notify60_report as r
from notify60_runs import EXP


class NotifyTest(unittest.TestCase):
    def test_counterexample(self):
        rows=r.n.c.verify(EXP/"contract")
        self.assertEqual([sum(t["seen"] for t in rows[j]) for j in r.n.c.JOBS],[9,9,1])
        self.assertEqual([sum(t["dirty"] for t in rows[j]) for j in r.n.c.JOBS],[27]*3)
        for bad in ("p60","unsafe60"):
            with self.assertRaises(ValueError):
                r.n.c.verify_rows(EXP/"contract"/(bad+".csv"),"c60")

    def test_cost_check(self):
        meta=json.loads((EXP/"runs/manifest.json").read_text())
        c=next(j for j in r.n.JOBS if j.endswith("C"))
        for i,v in [(0,"release"),(1,0),(2,-1)]:
            broken=copy.deepcopy(meta)
            broken["costs"][c][0][i]=v
            with self.assertRaises(ValueError):
                r.approval(broken)
        meta["costs"][c].pop()
        with self.assertRaises(ValueError):
            r.approval(meta)

    def test_all_in_rule(self):
        rows=[]
        costs={}
        for size in r.n.SIZES:
            for j in r.n.JOBS:
                baseline=j[-1]=="P"
                costs[j,size]=(1_200_000,120_000)
                rows.append(dict(job=j,n=size,made=size*15,ticks=120,mean_us=50005 if baseline else 49995,
                    slow_windows=3 if baseline else 0,status="behind" if baseline else "within",
                    p50_us=0,p95_us=0,p99_us=0,blocks_us=0,cpu_us=0,alloc_B=0,debt_end_us=0))
        pairs,totals=r.compare(rows,costs)
        self.assertTrue(all(t["net_us"]==-1 for t in pairs))
        self.assertTrue(all(t["pass_capacity"]==0 for t in totals))
        _,totals=r.compare(rows,{k:(600_000,120_000) for k in costs})
        self.assertTrue(all(t["pass_capacity"]==1 for t in totals))

    def test_chart_data(self):
        src=(EXP/"capacity.html").read_text(encoding="utf8")
        raw=json.loads(src.split("const raw=",1)[1].split(";",1)[0])
        self.assertEqual(len(raw),30)
        with (EXP/"stages.csv").open(encoding="utf8") as f:
            for row in csv.DictReader(f):
                j=row["job"]
                part=raw[f"{row['n']}-{j[0]}-{j[-1]}"]
                self.assertEqual(len(part["ticks"]),120)
                self.assertEqual(sum(v[3] for v in part["ticks"]),15*int(row["n"]))
                debt=part["start"]
                for t,_,_,_ in part["ticks"]:
                    debt=max(0,debt+t-50_000_000)
                self.assertEqual(round(debt/1000,3),float(row["debt_end_us"]))

    def test_alert_windows(self):
        ticks=[dict(t=i,size=size,wall_ns=50_000_000) for size in r.n.SIZES for i in range(120)]
        data={"test":(ticks,[])}
        self.assertTrue(all(t["starts"]==0 for t in r.alerts(data)))
        for t in ticks:
            if t["t"]>=60:
                t["wall_ns"]+=1
        self.assertTrue(all(t["first_alert"]==41 and t["starts"]==20 for t in r.alerts(data)))

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            r.report(EXP,out)
            self.assertEqual(len(list(out.iterdir())),10)
            for path in out.iterdir():
                self.assertEqual(path.read_bytes(),(EXP/path.name).read_bytes(),path.name)


if __name__=="__main__":
    unittest.main()
