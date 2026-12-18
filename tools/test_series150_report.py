import csv
import unittest
from unittest.mock import patch

import series150_report as r


class Series(unittest.TestCase):
    def test_real_calls(self):
        with (r.d.EXP/"work.csv").open() as f:
            rows=list(csv.DictReader(f))
        self.assertEqual(len(rows),6)
        for entry in rows:
            n=155648
            self.assertEqual(int(entry["made"]),128*n)
            self.assertEqual(int(entry["moved"])+int(entry["cycled"]),124*n)
            self.assertEqual(int(entry["moved"]),124*n if entry["job"].endswith("C") else 0)

    def test_fast_corruption(self):
        j="0A150C"
        c=r.d.JOBS[j]
        rows=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        for k,field in ((16,"direct"),(16,"turns"),(512,"marks"),(32,"raw"),(496,"hits"),
                        (504,"views"),(16,"dirty"),(512,"order"),(16,"ticking")):
            with self.subTest(field=field),patch.dict(rows[k],{field:rows[k][field]+1}),self.assertRaises(ValueError):
                list(r.d.annotate(rows,c))


if __name__=="__main__":
    unittest.main()
