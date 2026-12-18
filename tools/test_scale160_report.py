import unittest
from test_blast158_report import table,audit_case
import scale160_runs as d


class Scale(unittest.TestCase):
    def test_coverage(self):
        work=table(d.EXP,"work")
        self.assertEqual(len(work),6)
        for v in work:
            job=v["job"]
            n=d.JOBS[job][0]
            self.assertEqual(int(v["n"]),n)
            self.assertEqual(int(v["made"]),128*n)
            self.assertEqual(int(v["attempts"]),128*n)
            self.assertEqual(int(v["moved"]),126*n)
            if job.endswith("C"):
                self.assertEqual(int(v["records"]),4*int(v["packed"])*n//48)
        self.assertEqual(max(c[0] for c in d.JOBS.values()),233472)
        audit_case(self,d,"2A160C")

    def test_shape(self):
        rows=d.batch.h.host.records(d.EXP/"runs/2A160C-ticks.csv.gz")
        rows[481]["ticking"]=32
        with self.assertRaises(ValueError):
            list(d.annotate(rows,d.JOBS["2A160C"]))


if __name__=="__main__":
    unittest.main()
