import unittest

import guard108_report as r
from guard108_runs import EXP
from test_cross61_report import rebuild


class Round108Test(unittest.TestCase):
    def test_unpaid_refill(self):
        job,config,rows,*_=next(r.base.read(EXP,r.d))
        rows[512*22]["raw"]-=1
        with self.assertRaises(ValueError):
            list(r.d.base.annotate(rows,config))

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
