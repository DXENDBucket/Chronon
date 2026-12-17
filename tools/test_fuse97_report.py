import unittest

import fuse97_report as r
from fuse97_runs import EXP,h,JOBS,annotated,generated
from test_cross61_report import rebuild


class Round97Test(unittest.TestCase):
    def test_coverage(self):
        self.assertEqual(sum(v.count("Fuse97.mark(") for v in generated().values()),3)
        j=JOBS[1]
        for k,v in (("writes",17),("dirty",1)):
            rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
            rows[120][k]=v
            with self.assertRaises(ValueError):
                list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,7,self)


if __name__=="__main__":
    unittest.main()
