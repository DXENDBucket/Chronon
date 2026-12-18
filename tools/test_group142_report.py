import unittest

import group142_report as r


class Charge(unittest.TestCase):
    def test_equal_load(self):
        base=dict(ticks=360,made=45,part="all",p50_us=1,p95_us=1,p99_us=1,blocks_us=1,alloc_B=1,over50=0,cpu_us=2)
        seq=[dict(base,job="aP",mean_us=9),dict(base,job="aC",mean_us=12)]
        self.assertEqual(r.pairs({"parts":seq})[0]["mean_us"],-3)
        seq[1]["made"]=44
        with self.assertRaisesRegex(ValueError,"load"):
            r.pairs({"parts":seq})

    def test_release(self):
        import csv
        with (r.d.EXP/"lifecycle.csv").open() as f:
            data=[dict(job=t["job"],ticks=int(t["ticks"]),mean_us=float(t["mean_us"])) for t in csv.DictReader(f)]
        for row,item in zip(data,r.full(r.d.EXP,{"lifecycle":data}),strict=True):
            self.assertAlmostEqual(item["total_per_tick_us"],row["mean_us"]+
                    (item["cert_ms"]+item["release_ms"])*1000/row["ticks"],delta=0.00051)


if __name__=="__main__":
    unittest.main()
