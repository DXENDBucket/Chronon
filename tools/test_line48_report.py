import json
from pathlib import Path
import tempfile
import unittest

import line48_report as r


EXP=r.host.EXP


class LineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.expected=r.model(r.commands())
        cls.actual=r.trace(EXP/"runs/continuous.csv")

    def test_full_and_resume(self):
        seed=r.trace(EXP/"runs/seed.csv")
        resumed=r.trace(EXP/"runs/resumed.csv")
        self.assertEqual(self.actual,seed+resumed)
        self.assertEqual(len(self.actual),431)
        self.assertEqual(self.actual,self.expected)
        self.assertTrue(all(r.balance(row)==0 for row in self.actual))
        self.assertEqual([x["work"] for x in seed[-3:]],[6,6,8])
        self.assertEqual([x["work"] for x in resumed[:3]],[6,6,8])
        self.assertEqual([s["work"] for s in r.checkpoint(EXP/"runs/checkpoint.zip") if s["y"]==5],[6,6,8])

    def test_hopper_and_reads(self):
        queue=[s for s in self.actual if s["station"]=="queue"]
        ends={s["tick"]:s for s in queue if s["step"]=="end"}
        self.assertEqual([(t,ends[t]["source"],ends[t]["hopper"],ends[t]["input"]) for t in (1,9,17,25)],
                         [(1,2,1,0),(9,1,1,1),(17,0,1,2),(25,0,0,3)])
        reads=[(s["tick"],s["power"],s["work"]) for s in queue if s["step"]=="read"]
        self.assertEqual(reads,[(30,0,0),(30,1,0),(42,0,8),(42,1,8)])
        self.assertEqual([ends[t]["work"] for t in range(53,59)],[3,3,3,3,3,4])

    def test_callback_and_retry(self):
        full=[s for s in self.actual if s["station"]=="full"]
        def steps(tick):
            return [x["step"] for x in full if x["tick"]==tick]
        self.assertEqual(steps(43),["begin","take","refill","attempt","listener_filled","approved","end"])
        self.assertEqual(steps(44),["begin","take","cancel","attempt","denied","end"])
        self.assertNotIn(45,r.commands())
        self.assertEqual(steps(45),["begin","attempt","approved","finished","end"])
        # A hypothetical sleeper waiting only for the next input would never emit this attempt.
        faulty=[x for x in self.actual if x["station"]!="full" or x["tick"]!=45 or x["step"] in ("begin","end")]
        d=r.divergence(self.expected,faulty)
        self.assertEqual((d["tick"],d["station"],d["expected_event"]),(45,"full","45 full attempt"))

    def test_skip_duplicate_and_extra_rows(self):
        for idx in (0,117,len(self.actual)-1):
            with self.subTest(idx=idx):
                bad=self.actual.copy()
                bad.pop(idx)
                self.assertEqual(r.divergence(self.expected,bad)["row"],idx+1)
        self.assertEqual(r.divergence(self.expected,self.actual+self.actual[-1:])["expected"],"missing")
        i=next(j for j,x in enumerate(self.actual) if x["step"]=="denied")
        bad=self.actual.copy()
        bad[i]=dict(bad[i],input=2,output=1)
        self.assertEqual(r.balance(bad[i]),0)
        self.assertEqual(r.divergence(self.expected,bad)["field"],"input")

    def test_mutants_and_deletion(self):
        self.assertEqual(r.commands()[37],[("solo","on")])
        for case,t,key,delta in [("wake",37,"work",0),("double",38,"output",1),("early",37,"step",0),
                                 ("slot",38,"slots",0)]:
            with self.subTest(case=case):
                raw=r.trace(EXP/f"runs/{case}.csv")
                d=r.divergence(r.select(self.expected,37,t),raw)
                self.assertEqual((d["tick"],d["field"],d["balance"]),(t,key,delta))
                lack=r.trace(EXP/f"runs/idle-{case}.csv")
                self.assertTrue(all(x["power"]==0 and x["work"]==6 and x["input"]==1
                                    for x in lack if x["station"]=="solo"))

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            r.report(EXP,out)
            self.assertEqual(len(list(out.iterdir())),5)
            for p in out.iterdir():
                self.assertEqual(p.read_bytes(),(EXP/p.name).read_bytes(),p.name)
            page=(out/"replay.html").read_text(encoding="utf8")
            payload=json.loads(page.split("const data=",1)[1].split(";")[0])
            self.assertEqual(payload["reference"],self.expected)
            self.assertEqual(len(payload["failures"]),4)

    def test_reference_is_separate(self):
        vanilla=r.host.variant("reference")
        self.assertEqual(vanilla,r.host.SOURCE.read_text(encoding="utf8"))
        for needle in ("chronon","line_probe","LineLab","Boolean.getBoolean","System.getProperty"):
            self.assertNotIn(needle,vanilla)
        self.assertEqual(len({r.host.variant(k) for k in r.host.VARS}),5)

    def test_independent_rechecks(self):
        manifest=json.loads((EXP/"runs/manifest.json").read_text())
        for case,start in (("continuous",1),("resumed",37)):
            run=json.loads((EXP/f"recheck/{case}.json").read_text())
            self.assertEqual(run["candidate"],manifest["jars"]["reference"])
            self.assertEqual(run["probe"],manifest["jars"]["probe"])
            self.assertEqual(run["driver"],r.lab.digest(r.host.TEST))
            self.assertEqual(run["world"],manifest["input"][case])
            self.assertEqual(run["sha256"],manifest["files"][case+".csv"])
            self.assertEqual((run["case"],run["start"],run["end"],run["ok"],run["first"]),(case,start,64,True,None))
            self.assertEqual(run["rows"],len(r.select(self.expected,start,64)))

    def test_totals_alone_miss_wrong_slot(self):
        def receipt(path):
            return json.loads((EXP/path).read_text())
        pilot=receipt("pilot/verdict.json")
        ref=receipt("pilot/reference.json")
        fresh=receipt("recheck/slot.json")
        meta=receipt("runs/manifest.json")
        self.assertEqual(ref["candidate"],meta["jars"]["reference"])
        self.assertEqual(pilot["candidate"],meta["jars"]["slot"])
        self.assertEqual(pilot["candidate"],fresh["candidate"])
        self.assertEqual(pilot,dict(ref,candidate=pilot["candidate"]))
        self.assertEqual(pilot["sha256"],r.lab.digest(EXP/"pilot/slot.csv"))
        self.assertEqual((pilot["ok"],pilot["rows"]),(True,207))
        self.assertEqual(fresh["world"],meta["checkpoint"])
        self.assertEqual(fresh["driver"],r.lab.digest(r.host.TEST))
        self.assertEqual(fresh["probe"],meta["jars"]["probe"])
        self.assertEqual(fresh["sha256"],r.lab.digest(EXP/"recheck/slot.csv"))
        actual=r.trace(EXP/"recheck/slot.csv")
        expected=r.select(self.expected,37,64)
        first=r.divergence(expected,actual)
        self.assertEqual((fresh["ok"],fresh["rows"],fresh["first"]),(False,207,first))
        self.assertEqual((first["tick"],first["step"],first["field"]),(38,"finished","slots"))
        self.assertEqual(r.trace(EXP/"runs/slot.csv"),r.select(actual,37,38))
        for trace in (actual,expected):
            aggregate=[{k:str(v) for k,v in row.items() if k!="slots"} for row in trace]
            self.assertEqual(aggregate,r.table(EXP/"pilot/slot.csv"))


if __name__=="__main__":
    unittest.main()
