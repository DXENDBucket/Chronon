import unittest

import escape80_report as r
import escape80_runs as d
from test_cross61_report import rebuild


class EscapeTest(unittest.TestCase):
    def test_cancel(self):
        job,rows=next(d.m.inputs(d.EXP,d.JAVA,[d.DRIVER],extra=d.EXTRA))
        for key in ("attempts","seen","hash","open_ns","made"):
            data=rows.copy()
            data[7]=dict(data[7])
            data[7][key]="-2"
            with self.assertRaises(ValueError):
                r.verify(job,data)

    def test_rebuild(self):
        rebuild(r.report,d.EXP,3,self)


if __name__=="__main__":
    unittest.main()
