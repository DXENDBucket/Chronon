import unittest

import joint128_report as r


class Accounting(unittest.TestCase):
    def test_arrival_and_depletion(self):
        self.assertEqual(r.keys(511,64),(3*3840,2))
        self.assertEqual(r.keys(512,128),(4*3840,3))
        self.assertEqual(r.keys(12296,1536),(24*3840,1))
        row=dict(step=12296,encodes=1,learned=1,repeated=24*3840-1)
        r.inventory_check(row)
        with self.assertRaises(ValueError):
            r.inventory_check(row|{"repeated":row["repeated"]-1})

    def test_interval_and_cut(self):
        valid=dict(step=16,projected=0,restored=61440,cuts=1,encodes=1,learned=4,repeated=24572)
        quiet=dict(step=17,projected=61440,restored=0,cuts=0,encodes=0,learned=0,repeated=0)
        r.verify([valid,quiet])
        for key,val in (("restored",0),("cuts",2),("repeated",0),("learned",129)):
            with self.assertRaises(ValueError):
                r.verify([valid|{key:val},quiet])
        with self.assertRaises(ValueError):
            r.verify([valid,quiet|{"projected":0}])


if __name__=="__main__":
    unittest.main()
