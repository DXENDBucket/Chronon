import unittest

import stages88_report as r
from stages88_runs import EXP
from test_cross61_report import rebuild


class SnapshotsTest(unittest.TestCase):
    def test_reorder(self):
        ref=r.pressure(EXP/"runs/ref88.csv")
        rows=r.pressure(EXP/"runs/late88.csv")
        with self.assertRaises(ValueError):
            r.verify(rows,"pull88",ref)

    def test_dispatch(self):
        ref=r.pressure(EXP/"runs/ref88.csv")
        for step in (0,8,16,40,48,56,80):
            rows=r.pressure(EXP/"runs/pull88.csv")
            rows[step]["via"]^=1
            with self.assertRaises(ValueError):
                r.verify(rows,"pull88",ref)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
