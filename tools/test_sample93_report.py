import unittest

import sample93_report as r
from sample93_runs import EXP
from test_cross61_report import rebuild


class Round93Test(unittest.TestCase):
    def test_counterexample(self):
        rows=[(True,0,100_000_000)]+[(False,0,0)]*7
        self.assertFalse(r.meets(rows,10_000_000,501,0,0))
        self.assertTrue(r.meets(rows,10_000_000,500,0,1))
        self.assertEqual(r.maximum(lambda x:r.meets(rows,10_000_000,x,x,1)),500)
        self.assertEqual(r.maximum(lambda x:False),-1)
        self.assertEqual(r.maximum(lambda x:True),1000)

    def test_tail(self):
        rows=[(True,0,51_000_000)]*2+[(True,0,1_000_000)]*8+[(False,0,0)]*90
        self.assertTrue(r.meets(rows,10_000_000,1000,0,0))
        self.assertFalse(r.meets(rows,10_000_000,1000,0,1))
        self.assertTrue(r.meets(rows[:1]+rows[2:]+[(False,0,0)],10_000_000,1000,0,1))

    def test_rebuild(self):
        rebuild(r.report,EXP,3,self)


if __name__=="__main__":
    unittest.main()
