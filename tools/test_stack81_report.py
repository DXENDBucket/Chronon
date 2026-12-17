import unittest

import stack81_report as r
from stack81_runs import EXP,JOBS,h,bind,order,s,f
from unittest.mock import patch
from test_cross61_report import rebuild


class StackTest(unittest.TestCase):
    def test_signals(self):
        j=JOBS[1]
        rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
        for key in ("empty","skipped","hits","made","store","order"):
            data=rows.copy()
            data[-1]=dict(data[-1])
            data[-1][key]-=1
            with self.assertRaises(ValueError):
                with bind(),patch.object(s,"order",order):
                    f.validate(data,j)

    def test_y_wrap(self):
        self.assertEqual(order(1),31*(31+4096-58)+4096-58)
        self.assertNotEqual(order(61440),s.order(61440))

    def test_rebuild(self):
        rebuild(r.report,EXP,8,self)


if __name__=="__main__":
    unittest.main()
