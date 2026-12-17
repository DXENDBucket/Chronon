import unittest

import stride94_report as r
from stride94_runs import EXP,sites,annotated,h,JOBS
from test_cross61_report import rebuild


class Round94Test(unittest.TestCase):
    def test_stride(self):
        buckets=[0]*64
        for i in range(61440):
            buckets[(i%32+17*(i//32%32)+13*(i//1024))&63]+=1
        self.assertEqual([sites(8*j) for j in range(64)],buckets)

    def test_counts(self):
        j=JOBS[1]
        rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
        rows[128]["pulled"]-=1
        with self.assertRaises(ValueError):
            list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,7,self)


if __name__=="__main__":
    unittest.main()
