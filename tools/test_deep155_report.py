import csv
import unittest
from unittest.mock import patch
import deep155_report as r


class LongRun(unittest.TestCase):
    def test_all_slots(self):
        with (r.d.EXP/"final.csv").open() as f:
            data=list(csv.DictReader(f))
        self.assertEqual(len(data),32)
        for j in r.d.JOBS:
            saved=[v for v in data if v["job"]==j]
            self.assertEqual({int(v["chunk"]) for v in saved},set(r.depth.previous.d.SLOTS))
            for k,multiplier in (("product",1536),("slots",24),("stations",1)):
                self.assertEqual(sum(int(v[k]) for v in saved),61440*multiplier)
        raw=(r.d.EXP/"final/0A155C-99.bin").read_bytes()
        with self.assertRaisesRegex(ValueError,"coordinates"):
            r.depth.previous.disk(raw,98)

    def test_full_and_formal(self):
        with (r.d.EXP/"work.csv").open() as f:
            work=list(csv.DictReader(f))
        with (r.d.EXP/"edges.csv").open() as f:
            edges=list(csv.DictReader(f))
        self.assertEqual(len(work),2)
        for v in work:
            j=v["job"]
            n=61440
            dense=j.endswith("C")
            self.assertEqual([int(v[k]) for k in ("made","attempts","moved","cycled","drained","scans")],
                             [n*1536,n*1536,n*1534*dense,1510*n*(not dense),24*n*dense,24*dense])
            self.assertEqual({s["kind"]:int(s["ticks"]) for s in edges if s["job"]==j},
                             {"depletion":24,"refill":23,"regular":1473})

    def test_late_transition(self):
        j="0A155C"
        c=r.d.JOBS[j]
        rows=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        for k,key in ((11776,"added"),(12280,"drained"),(12296,"order")):
            with self.subTest(step=k,key=key),patch.dict(rows[k],{key:rows[k][key]+1}),self.assertRaises(ValueError):
                list(r.d.annotate(rows,c))


if __name__=="__main__":
    unittest.main()
