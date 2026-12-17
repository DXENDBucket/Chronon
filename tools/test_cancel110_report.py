import unittest

import cancel110_report as r
from cancel110_runs import EXP
from test_cross61_report import rebuild


class Round110Test(unittest.TestCase):
    def test_overlap(self):
        a=dict(added=0,encodes=0,saves=0,overlap=0,possible=0,outstanding=0,made=0,
               wall_ns=10,blocks_ns=5,alloc_B=0,encode_ns=0)
        rows=[dict(a,outstanding=1),dict(a,overlap=1,possible=1,encodes=1),dict(a),dict(a)]
        features=list(r.features(rows,1,3))
        self.assertEqual([t["label"] for t in features],["encode","none"])
        self.assertEqual(features[0]["prior"],1)
        self.assertEqual(len(r.classify(features)["extremes"]),1)

    def test_rebuild(self):
        rebuild(r.report,EXP,3,self)


if __name__=="__main__":
    unittest.main()
