"""Negative tests for the visit schedule, inventory masks, ownership gates and observed movement."""
from pathlib import Path
import csv
import tempfile
import unittest
import keep292_runs as k
import revision290_report as r
import walk293_report as walk
import churn_view as view


class Churn(unittest.TestCase):
    def test_reordered_ring_keeps_budget(self):
        data=r.read(k.lab.ROOT/"experiments/290/runs/0BM-pace233.csv.gz")
        targets=r.cadence(data,8)
        self.assertEqual(len(targets),248)
        for i in range(56,248,32):
            batch=targets[i:i+32]
            self.assertEqual(len(set(batch)),8)
            self.assertTrue(all(batch.count(pos)==4 for pos in batch))
            self.assertEqual(batch[:8],batch[8:16])
            self.assertEqual(batch[16:20],batch[20:24])
        # Same number of commands, same targets, wrong return times.
        a,b=data[512],data[514]
        a["x"],b["x"]=b["x"],a["x"]
        with self.assertRaises(ValueError):r.cadence(data,8)

    def test_two_adjacent_sites(self):
        p=k.lab.ROOT/"experiments/290/runs"
        self.assertEqual(r.mask((p/"0BM-site1.bin").read_bytes()),3)
        self.assertEqual(r.mask((p/"0BM-site5.bin").read_bytes()),1)
        with self.assertRaises(ValueError):r.mask((p/"0BM-site1.bin").read_bytes(),(3,))

    def test_no_retention_without_shadow(self):
        with tempfile.TemporaryDirectory(dir=k.lab.ROOT/".local") as tmp:
            path=Path(tmp)
            data=k.receipt(k.EXP/"runs","8BM")
            def test(row):
                with (path/"8BM-retain.csv").open("w",encoding="ascii",newline="") as f:
                    writer=csv.DictWriter(f,fieldnames=list(data[0]))
                    writer.writeheader()
                    writer.writerows(row)
                with self.assertRaises(ValueError):k.receipt(path,"8BM")
            for bad in ({"closed":"0"},{"mode":"live"},{"late":"1"},{"held":"1"},{"hooks":"2"},
                        {"peak":"2097153"},{"mismatch":"1"},{"hits":"0"}):
                with self.subTest(delta=bad):test([e|bad for e in data])

    def test_foreign_and_failed_writes(self):
        b=r.rows(k.lab.ROOT/"experiments/291/boundary.csv")
        bad=[(q["name"],q["reply"],q["disk"]) for q in b if q["reply"]!=q["disk"]]
        self.assertEqual(bad,[("foreign","9","10")])
        failed=[q for q in b if q["name"]=="failed"]
        self.assertEqual(len(failed),3)
        self.assertTrue(all(q["reply"]=="2" and q["held"]=="0" for q in failed))

    def test_timeline(self):
        d=view.portals()
        self.assertEqual(sum(len(q) for s in d.values() for q in s.values()),434)
        at=d["1BM"]["32"]
        self.assertEqual([(r["mask"],r["version"]) for r in at[:3]],[(0,0),(1,1),(3,2)])
        self.assertEqual(at[2]["equal"],0)
        self.assertEqual(at[2]["sections"],0)
        self.assertEqual(at[3]["sections"],1)

    def test_slow_walk_needs_motion_and_use(self):
        for j in walk.d.JOBS:
            line=r.rows(walk.d.EXP/"runs"/f"{j}-path.csv")
            summary=walk.path_check(line)
            self.assertEqual(summary["crossed"],2)
            for point,change in ((1,{"z":"12"}),(2,{"x":"3595.5"}),(4,{"input":"-1"}),
                                 (-1,{"use":"-1"}),(-1,{"tick":"12345"})):
                wrong=line.copy()
                wrong[point]=wrong[point]|change
                with self.assertRaises(ValueError):walk.path_check(wrong)


if __name__=="__main__":unittest.main()
