import unittest

import switch113_report as r
from switch113_runs import EXP
from test_cross61_report import rebuild


class Round113Test(unittest.TestCase):
    def test_early_read(self):
        for name in ("seen","bulk","later","turns","hits","remaining"):
            p,c=r.read(EXP,r.d)
            c[16*8][name]+=1
            with self.assertRaises(ValueError):
                r.verify(p,c)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
