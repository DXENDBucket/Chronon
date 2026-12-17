import unittest

import replay115_report as r
from replay115_runs import EXP
from test_cross61_report import rebuild


class Round115Test(unittest.TestCase):
    def test_small_exhaustive(self):
        from itertools import combinations
        from statistics import mean
        for width in (2,4,8):
            for k in range(5):
                counts=[r.d.count(s,width,8) for s in combinations(range(8),k)]
                self.assertAlmostEqual(mean(counts),r.d.expected(8,width,k))
                self.assertEqual(max(counts),min(8//width,k))

    def test_rebuild(self):
        rebuild(r.report,EXP,3,self)


if __name__=="__main__":
    unittest.main()
