import unittest

import reload118_report as r
from reload118_runs import EXP
from test_cross61_report import rebuild


class Round118Test(unittest.TestCase):
    def test_deferred_alias(self):
        p,c,x=r.read(EXP,r.d)
        c[24*1024+1]["slot0"]-=1
        with self.assertRaises(ValueError):
            r.verify(p,c,x)

    def test_rebuild(self):
        rebuild(r.report,EXP,2,self)


if __name__=="__main__":
    unittest.main()
