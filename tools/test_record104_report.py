import unittest

import record104_report as r
from record104_runs import EXP,h,JOBS,annotated
from test_cross61_report import rebuild


class Round104Test(unittest.TestCase):
    def test_evidence(self):
        j=next(j for j in JOBS if j.endswith("C"))
        for key in ["bulk","turns","order","dirty","fast"]:
            rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
            rows[128][key]+=1
            with self.assertRaises(ValueError):
                list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
