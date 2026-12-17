import unittest

import orbit103_report as r
from orbit103_runs import EXP
from test_cross61_report import rebuild


class Round103Test(unittest.TestCase):
    def test_escape(self):
        for key in ("bulk","hits","work","cool","stamp","checksum"):
            p,c=r.read(EXP,r.d)
            c[17*8][key]+=1
            with self.assertRaises(ValueError):
                r.verify(p,c)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
