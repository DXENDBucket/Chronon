import unittest
from test_blast158_report import table,audit_case
import scale161_runs as d
import scale161_repeat as repeat


class Scale(unittest.TestCase):
    def test_coverage(self):
        work=table(d.EXP,"work")
        self.assertEqual(len(work),6)
        for v in work:
            job=v["job"]
            n=(d.JOBS|repeat.JOBS)[job][0]
            self.assertEqual(int(v["n"]),n)
            self.assertEqual(int(v["made"]),128*n)
            self.assertEqual(int(v["attempts"]),128*n)
            self.assertEqual(int(v["moved"]),126*n)
            if job.endswith("C"):
                self.assertEqual(int(v["records"]),4*int(v["packed"])*n//56)
        self.assertEqual(max(c[0] for c in d.JOBS.values()),272384)
        audit_case(self,d,"2A161C")

    def test_repeated(self):
        samples=table(d.EXP,"same_steps")
        self.assertEqual(len(samples),5)
        self.assertEqual(len({row["ticks"] for row in samples}),1)
        self.assertEqual(sum(int(row["n"])==272384 for row in samples),3)
        for row in samples:
            self.assertEqual(int(row["made"]),int(row["n"])*int(row["ticks"]))

    def test_shape(self):
        rows=d.batch.h.host.records(d.EXP/"runs/2A161C-ticks.csv.gz")
        rows[481]["ticking"]=32
        with self.assertRaises(ValueError):
            list(d.annotate(rows,d.JOBS["2A161C"]))


if __name__=="__main__":
    unittest.main()
