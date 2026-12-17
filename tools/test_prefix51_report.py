from pathlib import Path
import tempfile
import unittest

import prefix51_report as report
import prefix51_runs as p


class PrefixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.main=report.read(p.EXP,"runs")

    def test_balance(self):
        self.assertEqual(len(self.main),24)
        for condition in report.CONDITIONS:
            pos=[row.index(condition) for row in p.ORDERS]
            self.assertEqual(sum(pos),10)
            if condition.startswith("A"):
                other=[row.index("B"+condition[-1]) for row in p.ORDERS]
                self.assertEqual(sorted(a-b for a,b in zip(pos,other,strict=True)),[-1,-1,1,1])
        self.assertEqual([p.plan(h)[0][1] for h in ("AI","AS","AF")],[0,64,4096])
        self.assertTrue(all(p.plan(h)[1:]==p.base.SUFFIX for h in report.CONDITIONS))
        with self.assertRaises(ValueError):
            p.plan("BX")

    def test_delivery(self):
        prefixes=list(report.prefix(self.main))
        self.assertEqual({t["pieces"] for t in prefixes},{0,1792,114688})
        audit=report.old.audit(self.main)
        self.assertEqual(len(audit),48)
        self.assertEqual({(t["made"],t["pending"]) for t in audit},{(1280,0)})
        rows=self.main["m0AS"]
        with p.settings("runs"):
            with self.assertRaises(ValueError):
                p.base.validate(rows,"m0AI")
            for i in (7,223,231,383,543):
                changed=rows.copy()
                changed[i]=dict(rows[i],made=0)
                with self.assertRaisesRegex(ValueError,"ordered production"):
                    p.base.validate(changed,"m0AS")
        self.assertEqual(p.base.plan("BI")[0],("idle",0,128,224))

    def test_threshold(self):
        f=lambda a,b,c:report.contrast(0,"repeat","mean_us",(a,b,c))
        self.assertEqual(f(0,1,2)["passed"],0)
        self.assertEqual(f(0,4,0)["passed"],0)
        self.assertEqual(f(1,4,0)["passed"],0)
        self.assertEqual(f(-5,-1,1)["passed"],1)
        def decisions(v):
            rows=[dict(group=i,stage=name,metric="mean_us",history=h,mean_us=x,
                       blocks_us=x,A_us=x+50,B_us=50)
                  for name in ("sparse","repeat") for i,b in enumerate(v)
                  for h,x in zip("ISF",(0,b,2),strict=True)]
            return [t["accept"] for t in report.decisions(list(report.contrasts(rows)))]
        self.assertEqual(decisions([2,2,2,-7]),[0,0])
        self.assertEqual(decisions([4,4,0,0]),[0,0])
        self.assertEqual(decisions([2,2,2,0]),[1,1])

    def test_pair_totals(self):
        shifts=list(report.contrasts(list(report.differences(self.main))))
        self.assertEqual(len(shifts),40)
        for i in (*range(4),"all"):
            for name in ("sparse","repeat"):
                sample={t["metric"]:t for t in shifts if t["stage"]==name and t["group"]==i}
                for key in ("I","S","F","S_I","F_I"):
                    self.assertAlmostEqual(sample["A_us"][key]-sample["B_us"][key],
                                           sample["mean_us"][key],delta=.002)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            report.report(p.EXP,out)
            self.assertEqual({t.name for t in out.glob("*.csv")},{t.name for t in p.EXP.glob("*.csv")})
            self.assertTrue((out/"history.html").is_file())
            for f in out.iterdir():
                self.assertEqual(f.read_bytes(),(p.EXP/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
