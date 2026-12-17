import unittest

import flow83_report as r
from flow83_runs import EXP
from test_cross61_report import rebuild


class FlowTest(unittest.TestCase):
    def test_mutant(self):
        data=r.pressure(EXP/"runs/stale83.csv")
        with self.assertRaises(ValueError):
            r.verify(data,"flow83",r.pressure(EXP/"runs/observe83.csv"))

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
