import unittest

import serve98_report as r
from serve98_runs import EXP
from test_cross61_report import rebuild


class Round98Test(unittest.TestCase):
    def test_sensitivity(self):
        p,c,x=r.read(EXP,r.d)
        with self.assertRaises(ValueError):
            r.verify(p,c,c)
        c[16*8+6]["power"]=1
        with self.assertRaises(ValueError):
            r.verify(p,c,x)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
