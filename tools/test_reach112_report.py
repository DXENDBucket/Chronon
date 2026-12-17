import unittest

import reach112_report as r
from reach112_runs import EXP,counters,digest,MODES,N
from test_cross61_report import rebuild


class Round112Test(unittest.TestCase):
    def test_shifts(self):
        for mode in MODES.values():
            self.assertEqual(sum(counters(k,mode)[0]["made"] for k in range(528)),64*N)
            self.assertEqual(counters(527,mode)[1],0)
        self.assertNotEqual(digest("single",0),digest("aligned",0))

    def test_rebuild(self):
        rebuild(r.report,EXP,4,self)


if __name__=="__main__":
    unittest.main()
