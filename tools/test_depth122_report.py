import unittest

import depth122_report as r
from depth122_runs import EXP
from test_cross61_report import rebuild


class Round122Test(unittest.TestCase):
    def test_impossible_skip(self):
        (_,_,rows,clock,enc,gc,_),=r.prior.read(EXP,r.d)
        r.prior.overlay(rows,enc,list(r.prior.clocks(clock,gc)))
        rows[16]["slots"]=1
        with self.assertRaises(ValueError):
            r.layers(rows,True)

    def test_residual_at_deadline(self):
        ordinary=dict(wall_ns=200_000,blocks_ns=100_000,encode_ns=150_000,made=0)
        sample=([ordinary]*7+[dict(ordinary,made=61440,blocks_ns=150_000)])*1520
        result=r.budgets(sample)
        self.assertEqual(len(result),9)
        self.assertEqual(result[2]["retained_wall_mean_us"],93.75)
        self.assertEqual(result[2]["retained_wall_p99_us"],100)
        self.assertEqual(result[5]["min_blocks_speedup"],3)
        self.assertEqual(result[-1]["status"],"no_finite_speedup")
        self.assertEqual(result[-1]["over_target_with_free_blocks_count"],0)
        sample[-1]=ordinary
        with self.assertRaises(ValueError):
            r.budgets(sample)

    def test_p99_threshold(self):
        quiet=dict(wall_ns=50_000_000,encode_ns=0)
        items=[quiet]*98+[dict(wall_ns=80_000_000,encode_ns=60_000_000),
                           dict(wall_ns=80_000_000,encode_ns=30_000_000)]
        limits=list(r.encoding_frontier(items))
        self.assertEqual(limits[0]["required_speedup"],2)
        self.assertEqual(limits[1]["p99_us"],50000)
        self.assertEqual(limits[1]["over50"],1)
        self.assertEqual(limits[-1]["over50"],0)
        self.assertEqual(next(r.encoding_frontier(items[1:]))["required_speedup"],"no_finite_speedup")

    def test_rebuild(self):
        rebuild(r.report,EXP,14,self)


if __name__=="__main__":
    unittest.main()
