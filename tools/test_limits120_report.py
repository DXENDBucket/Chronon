import unittest

import limits120_report as r
from limits120_runs import EXP,JOBS,annotated,h
from test_cross61_report import rebuild


class Round120Test(unittest.TestCase):
    def test_paired(self):
        j=JOBS[1]
        self.assertEqual(r.d.plan(j)[0][0],"lateC")
        rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
        rows[128]["slots"]-=1
        with self.assertRaises(ValueError):
            list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,5,self)


if __name__=="__main__":
    unittest.main()
