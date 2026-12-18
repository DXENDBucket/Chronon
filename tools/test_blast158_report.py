import csv
import unittest
from unittest.mock import patch
import blast158_report as r


def table(exp,name):
    with (exp/(name+".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def audit_case(test,d,j):
    c=d.JOBS[j]
    rows=list(d.annotate(d.batch.h.host.records(d.EXP/f"runs/{j}-ticks.csv.gz"),c))
    r.audit(rows,c,j,d.CHUNKS)
    t=next(row for row in rows if row["encodes"])
    for key in ("records","learned","exports","output","packed","cuts","logical","items","compared","meter"):
        with test.subTest(key=key),patch.dict(t,{key:t[key]+1}),test.assertRaises(ValueError):
            r.audit(rows,c,j,d.CHUNKS)


class Trees(unittest.TestCase):
    def test_damage(self):
        for arm in "UPC": audit_case(self,r.d,"0A158"+arm)

    def test_coverage(self):
        work=table(r.d.EXP,"work")
        self.assertEqual([t["job"] for t in work],list(r.d.JOBS))
        self.assertEqual(len(work),9)
        for row in work:
            self.assertEqual(int(row["made"]),155648*128)
            self.assertEqual(int(row["exports"]),int(row["cuts"])*(1 if row["job"].endswith("C") else 4864))

    def test_positions(self):
        self.assertEqual(r.counts(504,64,1024),(3,2,1))
        self.assertEqual(r.counts(512,128,1024),(4,3,1))
        self.assertEqual(r.counts(528,128,1024),(5,4,2))
        self.assertEqual(r.counts(12296,1536,12288),(24,1,24))


if __name__=="__main__":
    unittest.main()
