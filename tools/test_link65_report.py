import unittest

import link65_report as r
from link65_runs import EXP
from test_cross61_report import rebuild


class LinkTest(unittest.TestCase):
    def test_discrepancies(self):
        data=r.pressure(EXP/"runs/fast65.csv")
        for i,k in [(2*9+8,"cool"),(2*9+3,"hopper"),(3*9+4,"last"),
                    (2*9+6,"skips"),(2*9+7,"loot"),(5*9+5,"source"),(10*9+1,"out")]:
            rows=data.copy()
            rows[i]=dict(rows[i])
            rows[i][k]+=1
            with self.assertRaises(ValueError):
                r.verify(rows,True)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
