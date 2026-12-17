import unittest

import bursts73_report as r
import bursts73_runs as d
from wheel72_report import verify
from test_cross61_report import rebuild


class Bursts73Test(unittest.TestCase):
    def test_delivery(self):
        job,rows=next(d.m.inputs(d.EXP,d.JAVA,[d.DRIVER],extra=d.EXTRA))
        for key in ("hash","arm","edits","build_B","alloc_B"):
            data=rows.copy()
            data[1]=dict(data[1])
            data[1][key]="-1"
            with self.assertRaises(ValueError):
                verify(job,data,True)

    def test_rebuild(self):
        rebuild(r.report,d.EXP,3,self)


if __name__=="__main__":
    unittest.main()
