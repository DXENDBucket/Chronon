import csv
import unittest
from unittest.mock import patch

import capacity156_report as r


class Pressure(unittest.TestCase):
    def test_burst_and_backlog(self):
        def debt(*ticks):
            return r.window([{"wall_ns":t*1_000_000} for t in ticks])
        self.assertEqual(debt(5,120,30,1,49,50),(70_000_000,0,3))
        self.assertEqual(debt(1,60,100,60),(70_000_000,70_000_000,3))

    def test_all_chunks(self):
        with (r.d.EXP/"growth.csv").open() as f:
            growth=list(csv.DictReader(f))
        self.assertEqual([int(v["lines"]) for v in growth],[147456,196608,233472])
        for v in growth:
            self.assertEqual(int(v["completed"]),110*int(v["lines"]))
            self.assertEqual(int(v["chunks"]),48)
            self.assertGreaterEqual(int(v["target_completed"]),48)

    def test_geometry(self):
        for c in r.d.JOBS.values():
            self.assertEqual(r.d.plan(c),("refill",c[0],121,1033))
        self.assertEqual(r.d.wide.CHUNKS,32)
        with self.assertRaises(ValueError):
            r.d.plan((155648,2,-58))
        j="2A156C"
        c=r.d.JOBS[j]
        rows=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        for k,key in ((16,"marks"),(125,"ticking"),(512,"order")):
            with self.subTest(step=k,key=key),patch.dict(rows[k],{key:32}),self.assertRaises(ValueError):
                list(r.d.annotate(rows,c))


if __name__=="__main__":
    unittest.main()
