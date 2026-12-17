import unittest

import scatter77_report as r
import scatter77_runs as d
from stripe76_report import verify
from test_cross61_report import rebuild


class Scatter77Test(unittest.TestCase):
    def test_delivery(self):
        job,rows=next(d.m.inputs(d.EXP,d.JAVA,[d.DRIVER],extra=d.EXTRA))
        for key in ("hash","editHash","expanded","arm","edits","build_B","alloc_B"):
            data=rows.copy()
            data[1]=dict(data[1])
            data[1][key]="-1"
            with self.assertRaises(ValueError):
                verify(job,data,1)

    def test_rebuild(self):
        rebuild(r.report,d.EXP,3,self)


if __name__=="__main__":
    unittest.main()
