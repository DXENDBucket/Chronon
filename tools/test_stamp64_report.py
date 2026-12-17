import unittest

import stamp64_report as r
from stamp64_runs import EXP,JOBS,validate,h,verify_spy
from test_cross61_report import rebuild


class StampTest(unittest.TestCase):
    def test_reject_stale(self):
        with self.assertRaises(ValueError):
            verify_spy(EXP.parent/"61/runs/observer61.csv")

    def test_witness(self):
        j=JOBS[0]
        data=h.host.records(EXP/"runs"/(j+".csv.gz"))
        for arm in "QBC":
            rows=data.copy()
            i=next(i for i,t in enumerate(rows) if t["label"]==ord(arm))
            rows[i]=dict(rows[i],hits=0)
            with self.assertRaises(ValueError):
                validate(rows,j)

    def test_rebuild(self):
        rebuild(r.report,EXP,8,self)


if __name__=="__main__":
    unittest.main()
