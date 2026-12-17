import unittest

import load114_report as r
from load114_runs import EXP,hot,annotated,h,JOBS
from test_cross61_report import rebuild


class Round114Test(unittest.TestCase):
    def test_cadence(self):
        self.assertEqual(hot(128,"single"),0)
        self.assertEqual(hot(129,"single"),119)
        self.assertEqual([hot(k,"group") for k in range(128,136)],[105]*8)
        j=JOBS[0]
        rows=h.host.records(EXP/"runs"/(j+".csv.gz"))
        rows[129]["bulk"]+=1
        with self.assertRaises(ValueError):
            list(annotated(rows,j))

    def test_rebuild(self):
        rebuild(r.report,EXP,5,self)


if __name__=="__main__":
    unittest.main()
