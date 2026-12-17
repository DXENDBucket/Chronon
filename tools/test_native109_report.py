import unittest

import native109_report as r
from native109_runs import EXP
from test_cross61_report import rebuild


class Round109Test(unittest.TestCase):
    def test_concurrent_recovery(self):
        rows=[dict(debt=d,outstanding=w) for d,w in [(1,0),(0,2),(1,1),(0,0),(0,1)]]
        self.assertEqual(r.next_clear(rows,5),[3,3,3,3,-1])
        self.assertEqual(r.next_clear(rows,3),[-1]*3)

    def test_partial(self):
        with self.assertRaises(ValueError):
            r.episodes([dict(saves=1,debt=0,outstanding=0)]*10,1,9,8)

    def test_rebuild(self):
        rebuild(r.report,EXP,3,self)


if __name__=="__main__":
    unittest.main()
