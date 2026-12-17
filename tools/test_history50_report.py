import itertools
import json
from pathlib import Path
import tempfile
import unittest

import history50_events as events
import history50_report as r
from history50_runs import EXP, ORDERS, validate


class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main=r.read(EXP)
        cls.diag=r.read(EXP,r.jfr_probe)
        cls.saves=r.read(EXP,r.save_probe)

    def test_balance(self):
        items=set(r.CONDITIONS)
        self.assertEqual([set(col) for col in zip(*ORDERS)],[items]*4)
        edges=[pair for row in ORDERS for pair in zip(row,row[1:])]
        self.assertCountEqual(edges,itertools.permutations(items,2))
        self.assertEqual(len(self.main),16)
        self.assertEqual(len(self.diag),4)

    def test_same_suffix(self):
        checks=r.audit(self.main|self.diag|self.saves)
        self.assertEqual(len(checks),44)
        self.assertEqual({(t["made"],t["deliveries"],t["pending"]) for t in checks},{(1280,20,0)})
        self.assertEqual({(t["first"],t["last"]) for t in checks},{(284,443),(444,603)})
        for job,rows in self.main.items():
            self.assertEqual(len(rows),544)
            self.assertEqual(sum(t["made"] for t in rows[:224]),0 if job[-1]=="I" else 4096*28)
            for name,first in zip(r.STAGES,(348,508),strict=True):
                phase=r.slice_rows(rows,name)
                self.assertEqual([t["tick"] for t in phase],list(range(first,first+96)))
                self.assertEqual([t["made"] for t in phase],([0]*7+[64])*12)
                self.assertEqual({t["levels"] for t in phase},{1})

    def test_detect_corruption(self):
        clean=self.main["0AI"]
        for i,k in [(0,"order"),(224,"added"),(240,"levels"),(300,"made"),(440,"attempts"),(543,"tick")]:
            rows=clean.copy()
            rows[i]=dict(rows[i],**{k:rows[i][k]+1})
            with self.subTest(k=k),self.assertRaises(ValueError):
                validate(rows,"0AI")
        with self.assertRaisesRegex(ValueError,"input"):
            validate(clean,"0AF")
        with self.assertRaisesRegex(ValueError,"timing"):
            validate([dict(clean[0],blocks_ns=clean[0]["wall_ns"]+1),*clean[1:]],"0AI")
        with self.assertRaisesRegex(ValueError,"overlap"):
            validate([clean[0],dict(clean[1],begin_ns=clean[0]["begin_ns"]),*clean[2:]],"0AI")

    def test_exposure(self):
        counts={t["condition"]:t for t in r.exposure() if t["stage"]=="sparse"}
        self.assertEqual(counts["AI"]["before_formal"],1180160)
        self.assertEqual(counts["BI"]["before_formal"],4608)
        self.assertEqual(counts["BF"]["before_formal"],4096*28*9+4608)
        self.assertEqual(counts["BF"]["formal"],counts["BI"]["formal"])
        self.assertEqual(counts["AF"]["formal"],counts["AI"]["formal"])

    def test_summary_windows(self):
        totals=r.pooled(self.main)
        self.assertEqual(len(totals),8)
        self.assertEqual({(t["ticks"],t["made"]) for t in totals},{(384,3072)})
        runs,windows=r.process(self.main)
        self.assertEqual(len(runs),32)
        self.assertEqual(len(windows),320)
        self.assertEqual({t["made"] for t in windows},{128})
        self.assertEqual({(t["first"],t["last"]) for t in runs},{(348,443),(508,603)})
        for phase in runs:
            win=[t for t in windows if t["start"]>=0 and t["job"]==phase["job"] and t["stage"]==phase["stage"]]
            self.assertAlmostEqual(phase["mean_us"],sum(t["mean_us"] for t in win)/6,delta=.0011)

    def test_interaction_direction(self):
        pairs,shifts=r.paired(self.main)
        self.assertEqual((len(pairs),len(shifts)),(16,8))
        for t in shifts:
            self.assertAlmostEqual(t["interaction_us"],t["A_full_minus_empty_us"]-t["B_full_minus_empty_us"],places=4)
        fake={job:[dict(t,wall_ns=1000000*(1 if job.endswith("BF") else 3))
                   for t in rows] for job,rows in self.main.items()}
        self.assertEqual({t["interaction_us"] for t in r.paired(fake)[1]},{2000})

    def test_overlap_no_double_count(self):
        self.assertEqual(events.coverage(100,200,[(0,100),(200,290)]),0)
        self.assertEqual(events.coverage(100,200,[(102,160),(20,112),(150,180),(190,240)]),90)
        self.assertEqual(events.coverage(100,200,[(90,205),(105,170)]),100)
        self.assertEqual([events.stage(t) for t in (59,60,283,284,347,348,443,444,507,508)],
                         ["startup","prefix","prefix","warm1","warm1","first","first","warm2","warm2","second"])

    def test_compiler_time_is_not_pause_time(self):
        rows=self.diag["jAI"]
        marks=[dict(event="Tick50",tick=t["tick"],start_ns=i*1000,server=1,duration_ns=100)
               for i,t in enumerate(rows)]
        compiler=dict(event="Compilation",id=1,method="example.line.StonePress$Machine.advance",
                      start_ns=0,duration_ns=1100,success=1,server=0)
        result,trace=events.correlate("jAI",rows,[compiler,*marks])
        self.assertEqual((result[0]["inside"],result[0]["tick"]),(0,61))
        self.assertTrue(all(not t["union_ns"] for t in trace))
        with self.assertRaisesRegex(ValueError,"tick count"):
            events.correlate("jAI",rows,marks[:-1])

    def test_diagnostic_coverage(self):
        tables=events.analyse(EXP,self.diag)
        self.assertEqual(len(tables["overlap"]),544*4)
        self.assertEqual(len(tables["diagnostic"]),20)
        self.assertTrue(tables["jit"])
        for t in tables["overlap"]:
            self.assertTrue(0<=t["gc_ns"]<=t["vm_ns"]<=t["union_ns"]<=t["span_ns"])
            self.assertLessEqual(t["union_ns"],t["vm_ns"]+t["wait_ns"])

    def test_peaks(self):
        results=list(r.peaks(self.main))
        self.assertEqual(len(results),24)
        self.assertEqual(sum(t["experiment"]==49 for t in results),8)
        for t in results:
            self.assertAlmostEqual(t["wall_us"],t["blocks_us"]+t["other_us"])
            self.assertEqual(t["near"],404<=t["tick"]<=406)

    def test_save_span_bounds(self):
        rows=[dict(tick=403,wall_ns=1000,blocks_ns=200)]
        span=dict(tick=403,start_ns=100,duration_ns=300,ok=1)
        def table(*calls):
            return list(r.save_ticks("sAI",rows,calls))
        second=dict(span,start_ns=400,ok=0)
        sample=table(span,second)[0]
        self.assertEqual((sample["calls"],sample["ok"],sample["save_us"],sample["remainder_us"]),(2,1,.6,.2))
        for corrupt in [dict(tick=402),dict(start_ns=399),dict(start_ns=701),dict(ok=2),dict(duration_ns=501)]:
            with self.subTest(corrupt=corrupt),self.assertRaises(ValueError):
                table(span,dict(second,**corrupt))
        result=list(r.saving(EXP,self.saves))
        self.assertEqual({t["job"] for t in result if t["ok"]},{"sAI","sBI"})
        for t in result:
            self.assertAlmostEqual(t["wall_us"],t["blocks_us"]+t["save_us"]+t["remainder_us"])

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)
            r.report(EXP,path)
            self.assertEqual(len(list(path.iterdir())),14)
            for f in path.iterdir():
                self.assertEqual(f.read_bytes(),(EXP/f.name).read_bytes(),f.name)
            html=(path/"history.html").read_text(encoding="utf8")
            data=json.loads(html.split("const data=",1)[1].split(";")[0])
            self.assertEqual(len(data["windows"]),320)


if __name__=="__main__":
    unittest.main()
