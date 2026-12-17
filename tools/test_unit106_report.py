import unittest

import unit106_report as r
from unit106_runs import EXP,h,JOBS,annotated
from test_cross61_report import rebuild


class Round106Test(unittest.TestCase):
    def test_evidence(self):
        j=next(j for j in JOBS if j.endswith("C"))
        for key in ["reused","turns","order","fast","dirty"]:
            rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
            rows[128][key]+=1
            with self.assertRaises(ValueError):
                list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
