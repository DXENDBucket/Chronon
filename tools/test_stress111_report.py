import unittest

import stress111_report as r
from stress111_runs import EXP
from test_cross61_report import rebuild


class Round111Test(unittest.TestCase):
    def test_layout(self):
        jobs=r.d.JOBS
        self.assertEqual(len(jobs),9)
        for n in (61440,71680,76800):
            self.assertEqual([i%3 for i,c in enumerate(jobs.values()) if c[0]==n],
                             {61440:[0,2,1],71680:[1,0,2],76800:[2,1,0]}[n])

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
