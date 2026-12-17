from pathlib import Path
import tempfile
import unittest

import deploy58_runs as d
import deploy58_report as r


class DeployTest(unittest.TestCase):
    def test_separate_arms(self):
        for i in range(3):
            self.assertEqual(set(d.ORDER[i]),set("PSI"))
            self.assertEqual({g[i] for g in d.ORDER},set("PSI"))
        self.assertEqual(d.HOOKS["P"],[])
        self.assertNotIn("Gate55",d.scan())
        self.assertNotIn("Gate55",d.b.GUARD.read_text(encoding="utf8"))

    def test_criterion(self):
        groups={}
        for phase in r.PHASES:
            for g in (0,1,2,"all"):
                for arm in "PSI":
                    cost=10 if arm=="P" or (arm=="S" and g==0) else 8
                    groups[phase,arm,g]={k:cost for k in ("mean_us","p50_us","p95_us","p99_us",
                                                      "blocks_us","other_us","alloc_B","cpu_us")}
        groups["used","I","all"]["p99_us"]=11
        _,verdict=r.evaluate(groups)
        for t in verdict:
            self.assertEqual(t["pass_stage"],int(t["arm"]=="I" and t["phase"]!="used"))

    def test_corrupt_drain(self):
        job=d.JOBS[0]
        rows=d.h.host.records(d.EXP/"runs"/(job+".csv.gz"))
        end=next(t for t in rows if t["phase"]=="feed26" and t["t"]==96)
        end["order"]+=1
        with self.assertRaises(ValueError):
            d.validate(rows,job)

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            r.report(d.EXP,out)
            self.assertEqual(len(list(out.iterdir())),6)
            for path in out.iterdir():
                self.assertEqual(path.read_bytes(),(d.EXP/path.name).read_bytes(),path.name)


if __name__=="__main__":
    unittest.main()
