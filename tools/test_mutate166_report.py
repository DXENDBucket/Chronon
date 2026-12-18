import unittest
from unittest.mock import patch
import mutate166_report as r
from test_blast158_report import table


class Mutation(unittest.TestCase):
    def test_total(self):
        self.assertEqual(len(table(r.d.EXP,"groups")),5)
        for job in table(r.d.EXP,"mutations"):
            self.assertEqual(int(job["logical165"]),2*272384)
            self.assertEqual(int(job["offers"]),1 if job["job"][-1]=="C" else 272384)
            self.assertEqual(int(job["scans"]),2 if job["job"][-1] in "OP" else 1)

    def test_boundaries(self):
        for j in ("0A166O","0A166P","0A166C"):
            rows=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
            c=r.d.JOBS[j]
            for key,value in (("input_ns",rows[512]["wall_ns"]),("added",64),("ticking",48)):
                with patch.dict(rows[512],{key:value}),self.assertRaises(ValueError):
                    list(r.d.annotate(rows,c))


if __name__=="__main__":
    unittest.main()
