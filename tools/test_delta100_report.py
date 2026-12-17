import unittest

import delta100_report as r
from delta100_runs import EXP
from test_cross61_report import rebuild


class Round100Test(unittest.TestCase):
    def test_interference(self):
        a,=r.read(r.d.witness.EXP,r.d.witness)
        for key in ("inventory","prior","pipe_alias","source_alias","hits","stamp","work"):
            p,c=r.read(EXP,r.d)
            c[8*8][key]+=1
            with self.assertRaises(ValueError):
                r.verify(a,p,c)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
