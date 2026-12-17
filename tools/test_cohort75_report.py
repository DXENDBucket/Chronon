import unittest

import cohort75_report as r
import cohort75_runs as d
from test_cross61_report import rebuild


class CohortTest(unittest.TestCase):
    def test_cases(self):
        j,rows=next(d.m.inputs(d.EXP,d.JAVA,[d.DRIVER],extra=d.EXTRA))
        for k in ("width","checks","seed","made","merges"):
            data=[dict(t) for t in rows]
            data[-1][k]="-1"
            with self.assertRaises(ValueError):
                r.verify(j,data)

    def test_rebuild(self):
        rebuild(r.report,d.EXP,1,self)


if __name__=="__main__":
    unittest.main()
