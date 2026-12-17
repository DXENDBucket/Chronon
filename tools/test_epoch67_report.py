import unittest

import epoch67_report as r
from epoch67_runs import EXP
from test_cross61_report import rebuild


class EpochTest(unittest.TestCase):
    def test_mutants(self):
        baseline=r.pressure(EXP/"runs/epoch67.csv")
        wrong=r.pressure(EXP/"runs/mutant67.csv")
        for i in (17,18,27):
            sample=baseline.copy()
            sample[i]=wrong[i]
            with self.assertRaises(ValueError):
                r.verify(sample,"epoch67")

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
