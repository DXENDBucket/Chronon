import unittest

import batch107_report as r
from batch107_runs import EXP,annotate
from test_cross61_report import rebuild


class Round107Test(unittest.TestCase):
    def test_refill(self):
        j,c,rows,clock,e,gc,_=next(r.read(EXP))
        rows[512]["added"]-=1
        with self.assertRaises(ValueError):
            list(annotate(rows,c))
        clock[1]["up_ms"]+=4
        with self.assertRaises(ValueError):
            list(r.clocks(clock,gc))

    def test_brackets(self):
        t=[dict(step=0,begin_ns=100,wall_ns=20,encodes=0,encode_ns=0,issued=0,completed=0,pending=0)]
        g=[dict(begin_lo=95,begin_hi=101,end_lo=99,end_hi=105)]
        r.overlay(t,[],g)
        self.assertEqual((t[0]["possible"],t[0]["overlap"]),(1,0))

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
