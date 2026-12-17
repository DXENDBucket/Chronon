import unittest

import era105_report as r
from era105_runs import EXP
from test_cross61_report import rebuild


class Round105Test(unittest.TestCase):
    def test_switch(self):
        for key in ("reused","spill","swapped","output","order","cool"):
            p,c=r.read(EXP,r.d)
            c[16*8+5][key]+=1
            with self.assertRaises(ValueError):
                r.verify(p,c)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
