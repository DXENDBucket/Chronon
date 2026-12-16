from pathlib import Path
import tempfile
import unittest

import confirmed_report as r

EXP=r.run.EXP


class ConfirmedTests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"tables"
            r.report(EXP,out)
            expected={p.name:p.read_bytes() for p in EXP.iterdir() if p.suffix in (".csv",".html")}
            self.assertEqual(len(expected),7)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in out.iterdir()})

    def test_orders(self):
        plans=r.orders()
        for m in range(6):
            orders=[tuple(v%4 for v in p[4:] if v//4==m) for p in plans]
            self.assertEqual(len(set(orders)),4)
            self.assertEqual([orders.count(o) for o in orders],[3]*12)

    def test_trace(self):
        for source in r.TRACES:
            ref=r.reference(source)
            for (mode,row),v in ref.items():
                self.assertEqual(v["same"],(20,19,0)[mode%3] if row else 0)
                if row and mode%3==0:
                    self.assertEqual(v["payload"],14394)
                    self.assertEqual(v["changed"],0)

    def rows(self,mode,arm):
        data=r.read(EXP/"runs/0/batches.csv")
        return [s for s in data if s["window"]>=0 and s["mode"]==mode and s["arm"]==arm]

    def test_stale_timestamp(self):
        ref=r.reference(0)[3,1]
        a,b=self.rows(3,3)[:2]
        b.update(lo=a["hi"]+1,hi=a["hi"]+1,heads=0,head_ns=0,skip=20,bytes=0)
        with self.assertRaisesRegex(ValueError,"time advance"):
            r.audit(b,a,ref)

    def test_cannot_hide_writes(self):
        for arm in range(4):
            a,b=self.rows(5,arm)[:2]
            ref=r.reference(0)[5,1]
            for wrong in [dict(hits=1),dict(data=19),dict(heads=19),dict(bytes=b["bytes"]-1),
                          dict(forces=0),dict(peak=b["peak"]+1)]:
                with self.assertRaises(ValueError):
                    r.audit({**b,**wrong},a,ref)

    def test_paired_totals(self):
        tables=r.tables(EXP/"runs")
        self.assertEqual(len(tables["windows"]),288)
        for e in tables["effects"]:
            group=[p for p in tables["pairs"] if all(p[k]==e[k] for k in ("mode","base","arm"))]
            self.assertEqual(len(group),12)
            self.assertEqual(sum(p["saved_ms"]>0 for p in group),e["wins"])
            self.assertAlmostEqual(sum(p["saved_ms"] for p in group)/12,e["saved_ms"],places=5)
            self.assertLessEqual(e["leave_min_ms"],e["saved_ms"])
            self.assertGreaterEqual(e["leave_max_ms"],e["saved_ms"])
