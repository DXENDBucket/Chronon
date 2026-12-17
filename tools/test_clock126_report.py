import unittest
import clock126_runs as d


class Work(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.job=d.JOBS[0]
        cls.rows=d.drift.h.host.records(d.EXP/"runs"/(cls.job+".csv.gz"))

    def test_premature(self):
        for key in ("made","bulk","dirty","order","turns"):
            with self.subTest(key):
                seq=list(self.rows)
                seq[127]={**seq[127],key:seq[127][key]+1}
                with self.assertRaises(ValueError):
                    list(d.annotated(seq,self.job))

    def test_missing_tail(self):
        with self.assertRaises(ValueError):
            list(d.annotated(self.rows[:-1],self.job))


if __name__=="__main__":
    unittest.main()
