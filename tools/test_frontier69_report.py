import unittest

import frontier69_report as r
from frontier69_runs import EXP,JOBS,h,validate
from test_cross61_report import rebuild


class FrontierTest(unittest.TestCase):
    def test_signals(self):
        j=JOBS[1]
        rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
        for key in ("empty","skipped","hits","made","store","order"):
            data=rows.copy()
            data[-1]=dict(data[-1])
            data[-1][key]-=1
            with self.assertRaises(ValueError):
                validate(data,j)

    def test_rebuild(self):
        rebuild(r.report,EXP,8,self)


if __name__=="__main__":
    unittest.main()
