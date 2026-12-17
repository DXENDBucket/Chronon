import unittest

import noise119_report as r
from noise119_runs import EXP,JOBS,h,annotated
from test_cross61_report import rebuild


class Round119Test(unittest.TestCase):
    def test_empty(self):
        j=JOBS[0]
        rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
        rows[122]["made"]=1
        with self.assertRaises(ValueError):
            list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,3,self)


if __name__=="__main__":
    unittest.main()
