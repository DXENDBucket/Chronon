import csv
import json
from pathlib import Path
import tempfile
import unittest

import pace47_report as r


EXP=r.host.EXP


class PaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root=EXP/"runs"
        cls.verify=r.host.records(root/"verify.csv.gz")
        cls.raw=r.host.records(root/"0-detail.csv.gz")

    def test_oracle(self):
        r.host.validate(self.verify)
        for key in ("legacy","moved","tests","reused"):
            bad=self.verify.copy()
            bad[0]=dict(bad[0],**{key:"9999999"})
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,"experiment 01 mismatch"):
                r.host.validate(bad)

    def test_corruption(self):
        for key in ("motion","predicates","results","route","reused","path"):
            bad=self.raw.copy()
            bad[0]=dict(bad[0],**{key:"123456"})
            with self.subTest(key=key),self.assertRaises(ValueError):
                r.host.match(bad,self.verify,"HIB")
        for key in ("children_ns","entities_n","chunks_n","cpu_start","begin_ns","t","setup_ns"):
            bad=self.raw.copy()
            bad[0]=dict(bad[0],**{key:str(10**15) if key!="setup_ns" else "0"})
            with self.subTest(key=key),self.assertRaises(ValueError):
                r.decode(bad,"detail",0,"HIB")
        with self.assertRaisesRegex(ValueError,"unexpected probes"):
            r.decode(self.raw,"light",0,"HIB")

    def test_coverage_and_clock(self):
        rows=r.decode(self.raw,"detail",0,"HIB")
        self.assertEqual([s["entities_n"] for s in rows],[3]*241+[1]*1079)
        for s in rows:
            self.assertEqual(sum(s["parts"].values()),s["wall_ns"])
            self.assertEqual(s["rest"],sum(v for k,v in s["parts"].items() if k!="query"))
        a=[s for s in rows if s["phase"]=="paced_small" and s["path"]=="H" and s["t"]>=0]
        self.assertEqual(len(a),120)
        stats=r.summary(a)
        self.assertEqual(stats["span_cpu_us"],r.us((a[-1]["cpu_end"]-a[0]["cpu_start"])/120))
        self.assertGreaterEqual(stats["span_cpu_us"],stats["tick_cpu_us"])
        self.assertEqual(r.ranks(list(range(1,61)))["p99_us"],.06)

    def test_short_alarm(self):
        a=[dict(kind="light",fork=0,path="B",phase="q16384",t=i,tick=300+i,
                wall_ns=51_000_000,qout=0,done=0) for i in range(60)]
        blocks=r.windows(a)
        self.assertEqual(blocks[-1]["streak"],3)
        self.assertEqual(blocks[-1]["end_debt_us"],60_000)
        a[20]["wall_ns"]=31_000_000
        self.assertEqual(r.windows(a)[-1]["streak"],1)
        with self.assertRaisesRegex(ValueError,"incomplete"):
            r.windows(a[1:])

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            r.report(EXP,out)
            self.assertEqual(len(list(out.iterdir())),13)
            for p in out.iterdir():
                self.assertEqual(p.read_bytes(),(EXP/p.name).read_bytes(),p.name)
            def table(name):
                with (out/(name+".csv")).open(encoding="utf8") as file:
                    return list(csv.DictReader(file))
            self.assertEqual(len(table("ticks")),4320)
            self.assertEqual(len(table("windows")),216)
            self.assertEqual(len(table("probe")),27)
            same_position=table("positions")
            self.assertEqual(len(same_position),36)
            self.assertTrue(all(x["base_fork"]!=x["batch_fork"] for x in same_position))
            self.assertEqual(sum(float(x["mean_us"])<0 for x in same_position if x["kind"]=="light"),18)
            self.assertEqual(len(table("strata")),12)
            self.assertEqual(sum(int(v["calls"]) for v in table("validation")),42_973_786)
            self.assertEqual(sum(int(v["hits"]) for v in table("validation")),21_485_017)
            for x in table("summary"):
                if x["kind"]=="detail":
                    self.assertAlmostEqual(sum(float(x[k+"_us"]) for k in r.PARTS),float(x["mean_us"]),delta=.001)
                else:
                    self.assertEqual(x["query_us"],"")
            page=(out/"budget.html").read_text(encoding="utf8")
            payload=json.loads(page.split("const data=",1)[1].split(";")[0])
            self.assertEqual(len(payload["rows"]),4320)
            self.assertEqual(payload["parts"],list(r.PARTS))


if __name__=="__main__":
    unittest.main()
