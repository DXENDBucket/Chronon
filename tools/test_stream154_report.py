import csv
import unittest
from unittest.mock import patch

import stream154_report as r


class Ordered(unittest.TestCase):
    def test_all_edges_charged(self):
        with (r.d.EXP/"edge_ticks.csv").open() as f:
            cells=list(csv.DictReader(f))
        self.assertEqual(len(cells),12)
        for j,(n,_,_) in r.d.JOBS.items():
            rows=[v for v in cells if v["job"]==j]
            self.assertEqual([(int(v["step"]),v["kind"],int(v["made"]),int(v["added"]),
                               int(v["drained"])) for v in rows],
                             [(504,"depletion",n,0,n*int(j.endswith("C"))),(512,"refill",n,n*64,0)])

    def test_full_lifecycle(self):
        with (r.d.EXP/"work.csv").open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(set(r.d.JOBS),{v["job"] for v in rows})
        for v in rows:
            n=155648
            covered=126 if v["job"].endswith("C") else 124
            self.assertEqual([int(v[k]) for k in ("made","attempts","moved","turns","drained")],
                             [128*n,128*n,covered*n,(288-2*covered)*n,(covered-124)*n])

    def test_depletion_path(self):
        j="0A154C"
        c=r.d.JOBS[j]
        rows=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        for k,key in ((504,"drained"),(504,"turns"),(504,"order"),(512,"scans"),
                      (512,"added"),(1016,"moved"),(1032,"empty")):
            with self.subTest(step=k,key=key),patch.dict(rows[k],{key:0 if rows[k][key] else 1}),self.assertRaises(ValueError):
                list(r.d.annotate(rows,c))
        with self.assertRaises(ValueError):
            list(r.d.annotate(rows[:-1],c))


if __name__=="__main__":
    unittest.main()
