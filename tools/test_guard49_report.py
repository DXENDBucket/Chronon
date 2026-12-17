import json
from pathlib import Path
import tempfile
import unittest

import guard49_report as g
from guard49_contract import EXP, source


class EmptyInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jars,cls.seen=g.contract(EXP)
        cls.data=g.timing(EXP,cls.jars)
        cls.groups,cls.processes,cls.checks,cls.spans=g.grouped(cls.data)

    def test_minimal_change(self):
        base=source("A")
        self.assertEqual(base,g.host.h.SOURCE.read_text(encoding="utf8"))
        self.assertEqual(source("B").replace("if (input.get(0).isEmpty()) return;\n            ",""),base)
        self.assertIn("hasNeighborSignal",source("B"))
        self.assertNotIn("((Machine)entity).advance",source("D"))
        with self.assertRaises(ValueError):
            source("other")

    def test_observable_queries(self):
        self.assertEqual([(t["tick"],t["A_reads"],t["B_reads"]) for t in self.seen
                          if t["A_reads"]!=t["B_reads"]],[(1,1,0),(10,1,0)])
        self.assertEqual([min(t["tick"] for t in self.seen if t["station"]==s and t["output"])
                          for s in (0,1,2)],[9,8,9])
        raw={k:g.r.table(EXP/f"observe/{k}.csv") for k in "AB"}
        raw["B"][0].update(reads="1",directions="e")
        with self.assertRaisesRegex(ValueError,"observed"):
            g.observations(raw)

    def test_real_callback_counts(self):
        for job in ("vA","vB"):
            self.assertEqual({row["calls"] for row in self.data[job]},{4096})
        for phase,n in (("idle",0),("sparse",64),("busy",4096),("again",0)):
            a=[t for t in self.data["vA"] if t["phase"]==phase]
            b=[t for t in self.data["vB"] if t["phase"]==phase]
            self.assertEqual({x["signals"]-y["signals"] for x,y in zip(a,b,strict=True)},{4096-n})
        feed=[t["signals"] for t in self.data["vB"] if t["phase"]=="feed"]
        self.assertEqual(feed,[0]+([0]*8+[512]*7+[1024])*2)

    def test_call_site_history(self):
        paths={(t["mode"],t["phase"]):t for t in g.exposure()}
        self.assertEqual(paths["A","sparse"]["before_phase"],224*4096)
        self.assertEqual(paths["B","sparse"]["before_phase"],0)
        self.assertEqual(paths["B","sparse"]["warmup"],64*64+8*64)
        self.assertEqual(paths["B","busy"]["formal"],paths["A","busy"]["formal"])
        self.assertEqual(paths["B","feed"]["formal"],512*(48+6))

    def test_input_and_delivery(self):
        for (job,name),rows in self.groups.items():
            self.assertEqual(len(rows),96)
            self.assertEqual(sum(t["made"] for t in rows),
                             dict(idle=0,sparse=768,busy=49152,feed=3072,again=0)[name])
            self.assertEqual(rows[-1]["pending"],0)
            if name=="feed":
                self.assertEqual([t["t"] for t in rows if t["made"]],[15,31,47,63,79,95])
            if job.endswith("D"):
                self.assertEqual(name,"idle")
        batches=g.flows(self.data)
        self.assertEqual(len(batches),8)
        self.assertEqual({(t["added"],t["made"],t["carry_in"],t["end"],t["drain_ticks"])
                          for t in batches},{(4096,4096,512,0,16)})

    def test_reject_mutations(self):
        for name,key in (("vB","signals"),("vA","calls"),("0A","made"),("0B","attempts"),
                         ("0A","order"),("1B","added"),("1A","t"),("2B","tick")):
            rows=g.host.records(EXP/f"runs/{name}.csv.gz")
            rows[-1][key]+=1
            with self.subTest(name=name,key=key),self.assertRaises(ValueError):
                list(g.annotated(rows,name))
        rows=g.host.records(EXP/"runs/1D.csv.gz")
        rows[0]["blocks_ns"]=rows[0]["wall_ns"]+1
        with self.assertRaisesRegex(ValueError,"timing"):
            list(g.annotated(rows,"1D"))

    def test_paired_units(self):
        a,c=g.pairs(self.groups)
        self.assertEqual(len(c),4)
        self.assertEqual(len(a),23)
        self.assertEqual(len(self.processes),43)
        self.assertEqual(sum(len(t) for t in self.groups.values()),4128)
        self.assertEqual(sum(t["pair"]=="BD" for t in a),3)
        self.assertEqual([s.replace("D","") for s in g.host.ORDERS],["AB","BA","AB","BA"])
        for row in a:
            self.assertAlmostEqual(row["saved_us"],row["left_us"]-row["right_us"],delta=.0011)
        self.assertEqual(len(self.spans),4*43)

    def test_level_coverage(self):
        changes=g.transitions(self.data)
        for job in self.data:
            got=[(r["tick"],r["levels"]) for r in changes if r["job"]==job]
            expected=[(60,3)] if job.startswith("v") or job.endswith("D") else [(60,3),(301,1)]
            self.assertEqual(got,expected)

    def test_quantiles_and_threshold(self):
        row=self.groups["0A","idle"][0]
        observations=[dict(row,wall_ns=50_000_000) for _ in range(96)]
        self.assertEqual(g.summary(observations)["over50"],0)
        observations[-1]["wall_ns"]+=1000
        result=g.summary(observations)
        self.assertEqual((result["p95_us"],result["p99_us"],result["over50"]),(50000,50001,1))
        self.assertEqual(len(g.windows(observations)),4)

    def test_reproduction(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            g.report(EXP,out)
            self.assertEqual(len(list(out.iterdir())),13)
            for file in out.iterdir():
                self.assertEqual(file.read_bytes(),(EXP/file.name).read_bytes(),file.name)
            text=(out/"guard.html").read_text(encoding="utf8")
            data=json.loads(text.split("const data=",1)[1].split(";")[0])
            self.assertEqual(len(data["series"]),43)
            self.assertEqual(len(data["summary"]),11)


if __name__=="__main__":
    unittest.main()
