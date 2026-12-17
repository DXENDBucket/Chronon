import unittest

import proof121_report as r
from proof121_runs import EXP,h,JOBS,annotated
from test_cross61_report import rebuild


class Round121Test(unittest.TestCase):
    def test_mutations(self):
        for j in JOBS[:2]:
            for key in (("reused","bulk","dirty","order") if j.endswith("C") else ("made","order","attempts")):
                rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
                rows[128][key]+=1
                with self.assertRaises(ValueError):
                    list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
