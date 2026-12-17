import unittest

import view96_report as r
from view96_runs import EXP
from test_cross61_report import rebuild


class Round96Test(unittest.TestCase):
    def test_suffix(self):
        for k in ("turns","order","pre","input","output","cool","stamp","checksum"):
            p,c=r.read(EXP,r.d)
            c[16*8][k]+=1
            with self.assertRaises(ValueError):
                r.verify(p,c)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
