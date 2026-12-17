import unittest

import dense99_report as r
from dense99_runs import EXP
from test_cross61_report import rebuild


class Round99Test(unittest.TestCase):
    def test_identity(self):
        a,_=r.read(r.d.view.EXP,r.d.view)
        b,=r.read(EXP,r.d)
        b[8*8]["pipe_alias"]=1
        with self.assertRaises(ValueError):
            r.verify(a,b)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
