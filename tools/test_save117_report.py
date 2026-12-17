import unittest

import save117_report as r
from save117_runs import EXP
from test_cross61_report import rebuild


class Round117Test(unittest.TestCase):
    def test_same_output(self):
        row=dict.fromkeys(("entering","leaving","press","pipe","before","after","input","out","source","hopper","progress","cool"),1)
        diff=r.compare(row,dict(row,pipe=2,entering=2))
        self.assertEqual(diff,dict(state=0,order=1,ranks=0,contents=1,commit=0))

    def test_rebuild(self):
        rebuild(r.report,EXP,4,self)


if __name__=="__main__":
    unittest.main()
