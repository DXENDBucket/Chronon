from collections import Counter
from pathlib import Path
from statistics import fmean
import tempfile
import unittest

import wal_report as w


ROOT=w.run.EXP


class JournalTests(unittest.TestCase):
    def test_recompute(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"results"
            w.report(ROOT,dest)
            expected={p.name:p.read_bytes() for p in ROOT.iterdir() if p.suffix in {".html",".csv"}}
            self.assertEqual(len(expected),8)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in dest.iterdir()})

    def test_cuts(self):
        rows=w.rows(ROOT/"runs/cuts.csv")
        w.verify_cuts(rows)
        for i,key,x in [(161,"left",2),(162,"committed",0),(323,"right",2),
                        (324,"consumed",162),(0,"missing_confirmed",0)]:
            with self.subTest(i=i,key=key):
                bad=[r.copy() for r in rows]
                bad[i][key]=x
                with self.assertRaises(ValueError):
                    w.verify_cuts(bad)

    def test_decoder(self):
        with tempfile.TemporaryDirectory() as tmp:
            w.run.fixture.prepare(tmp=Path(tmp))
            base=(Path(tmp)/"before").read_bytes()
        log=(ROOT/"runs/move.wal").read_bytes()
        self.assertEqual([n for n,_ in w.replay(base,log,[2,2])],[162,162])
        for data in [log[:162]*2,log[162:]+log[:162],log[:-1],log+b"x",
                     log[:120]+bytes([log[120]^1])+log[121:]]:
            with self.assertRaises(ValueError):
                w.replay(base,data,[2,2])
        with self.assertRaises(ValueError):
            w.replay(base[:-1],log,[2,2])

    def test_fields(self):
        rows=w.rows(ROOT/"fields.csv")
        self.assertEqual(Counter(x["changed"] for x in rows),{3:471,2:9})
        self.assertEqual(sum(x["count_at"]!=112 or x["last_at"]!=210 for x in rows),15)
        self.assertEqual(sum(x["count_only"] for x in rows),0)
        self.assertTrue(all(x["before"]+1==x["after"] and x["last_new"]!=x["last_old"] for x in rows))

    def test_schedule(self):
        plans=[w.run.order(f) for f in range(8)]
        for i in (0,4,8):
            block=[s[i:i+4] for s in plans]
            for col in zip(*block):
                self.assertEqual(sorted(col),list("00112233"))
            edges=Counter((a,b) for row in block for a,b in zip(row,row[1:]))
            self.assertEqual(edges,{(a,b):2 for a in "0123" for b in "0123" if a!=b})

    def test_costs(self):
        table=w.rows(ROOT/"batches.csv")
        windows=w.rows(ROOT/"windows.csv")
        self.assertEqual(len(table),768)
        self.assertEqual(len(windows),64)
        for win in windows:
            f,i,a=win["fork"],win["window"],win["arm"]
            group=[r for r in table if r["fork"]==f and r["window"]==i]
            raw=w.rows(ROOT/f"runs/{f}/batches.csv")[(i+4)*12:(i+5)*12]
            self.assertEqual(len(group),12)
            self.assertEqual(sum(r["bytes"] for r in group),[7455961,3530521,16311,16311][a])
            for b,r in zip(group,raw,strict=True):
                self.assertEqual(b["response"],r["ack"]-r["due"])
                self.assertEqual(b["work"],sum(b[k] for k in ("encode","write","force")))
                self.assertEqual(b["work"]+b["queue"],b["response"])
                self.assertEqual(b["unfinished"],sum(x["ack"]>r["due"] for x in raw[:b["tick"]]))
            self.assertEqual(win["service"],sum(r["work"] for r in group))
            self.assertEqual(win["active"],sum(win[k] for k in ("setup","service","close","recovery","export")))
            self.assertGreaterEqual(win["paced"],win["active"])
            self.assertEqual(win["export"]>0,a!=0)
        for budget in w.export_budget(windows):
            def mean(a):
                return fmean(r["active"] for r in windows if r["arm"]==a and budget["fork"] in (-1,r["fork"]))
            self.assertAlmostEqual(budget["gap"],mean(budget["arm"])-mean(0))
            self.assertAlmostEqual(budget["limit"]+budget["fixed"],mean(0))
            self.assertAlmostEqual(budget["cut_percent"],100*budget["gap"]/budget["export"],places=4)
