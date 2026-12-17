import unittest

import gather86_report as r
from gather86_runs import EXP
from test_cross61_report import rebuild


class TransferTest(unittest.TestCase):
    def test_invalidation(self):
        data=r.pressure(EXP/"runs/fast86.csv")
        bad=r.pressure(EXP/"runs/bad86.csv")
        for step in (16,24,56,64):
            rows=data.copy()
            rows[step]=bad[step]
            with self.assertRaises(ValueError):
                r.verify(rows,"fast86")

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
