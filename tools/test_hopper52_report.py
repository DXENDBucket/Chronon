from pathlib import Path
import tempfile
import unittest

import hopper52_report as r
from hopper52_runs import JOBS,N,annotated,diagnostics,host,plan,predicted,EXP


class HopperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=r.read(EXP/"runs")

    def test_pulse_model(self):
        for phase,slots in [("feed0",1),("feed26",27)]:
            for n in (0,64,512,N):
                for t in range(129):
                    active=N-n+n*int(t%8==0)
                    add=n*int(t<128 and t%16==0)
                    self.assertEqual(predicted(phase,t,n,129),(active,(active-add)*27+add*slots,add))
        self.assertEqual(predicted("sparse",7,64,160),(N,N*27,0))

    def test_balanced(self):
        self.assertEqual(set(self.data),set(JOBS))
        self.assertEqual(len(list(r.paired(list(r.processes(self.data))))),16)
        for mode in "LT":
            self.assertEqual([plan(f"{i}A{mode}")[2][0] for i in range(4)],["feed0","feed26"]*2)
        for job,source in self.data.items():
            for phase in ("feed0","feed26"):
                self.assertEqual([len(r.select(source,phase,k)) for k in ("refill","drain","push","cooldown")],
                                 [5,1,6,84])
                self.assertEqual(sum(t["made"] for t in source if t["phase"]==phase),32768)
                self.assertEqual(r.select(source,phase)[-1]["pending"],0)
                self.assertEqual(r.select(source,phase)[-1]["step"],128)

    def test_fail_closed(self):
        stages=plan("cAC")
        path=EXP/"runs"
        raw=host.records(path/"cAC.csv.gz")
        detail=host.records(path/"cAC-pull.csv.gz")
        for i,k in [(0,"simulated"),(1,"pulls"),(3,"tickers"),(385,"vanilla"),(384,"commit"),
                    (384,"order_error"),(384,"hits"),(513,"other"),(641,"clocked"),(514,"tick")]:
            damaged=detail.copy()
            damaged[i]=dict(detail[i],**{k:detail[i][k]+1})
            with self.subTest(k=k),self.assertRaises(ValueError):
                list(diagnostics(annotated(raw,stages),damaged,"C",stages))
        for i,k in [(384,"added"),(400,"order"),(641,"made"),(0,"levels")]:
            changed=raw.copy()
            changed[i]=dict(raw[i],**{k:0})
            with self.assertRaises(ValueError):
                list(annotated(changed,stages))
        with self.assertRaises(ValueError):
            list(annotated(raw[:-1],stages))

    def test_neighbors(self):
        samples=list(r.local_control(self.data))
        self.assertEqual(len(samples),80)
        self.assertEqual({t["step"] for t in samples},{48,64,80,96,112})
        for t in samples:
            self.assertAlmostEqual(t["pulse_us"]-t["sides_us"],t["excess_us"],delta=.0011)
        rows=self.data["0AL"].copy()
        rows[384+47]=dict(rows[384+47],made=1)
        with self.assertRaisesRegex(ValueError,"neighbors"):
            list(r.local_control({"0AL":rows}))

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            r.report(EXP,out)
            self.assertEqual(len(list(out.iterdir())),7)
            for f in out.iterdir():
                self.assertEqual(f.read_bytes(),(EXP/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
