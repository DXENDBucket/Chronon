import unittest

import term95_report as r
from term95_runs import EXP,annotated,h,JOBS
from test_cross61_report import rebuild


class Round95Test(unittest.TestCase):
    def test_dispatch(self):
        j=JOBS[0]
        for k in ("turns","made","store","raw"):
            rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
            rows[128][k]-=1
            with self.assertRaises(ValueError):
                list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
