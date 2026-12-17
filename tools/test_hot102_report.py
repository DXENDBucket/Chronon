import unittest

import hot102_report as r
from hot102_runs import EXP,domain,replay
from test_cross61_report import rebuild


class Round102Test(unittest.TestCase):
    def test_exposure(self):
        self.assertEqual(len(list(domain())),560)
        for action in ("alias","take","cool"):
            case=(2,0,1,0,action)
            self.assertTrue(replay(case,"hit")["wrong"])
            self.assertEqual(bool(replay(case,"writes")["wrong"]),action=="alias")
            self.assertFalse(replay(case,"exposure")["bulk"])

    def test_absent(self):
        self.assertTrue(replay((1,0,1,6,"stale"),"exposure")["bulk"])

    def test_rebuild(self):
        rebuild(r.report,EXP,3,self)


if __name__=="__main__":
    unittest.main()
