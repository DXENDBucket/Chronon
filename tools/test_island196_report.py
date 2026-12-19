import unittest

import island196_report as r


class Island(unittest.TestCase):
    def test_invalidate_after_borrow(self):
        rows=r.ref.read(r.d.EXP/"runs/S0N.csv.gz")
        r.audit(rows,"S0N")
        self.assertEqual((rows[896]["clear"],rows[896]["reuse"],rows[904]["reuse"]),(2,r.SIZE,0))
        self.assertEqual(rows[904]["holds"],r.SIZE)
        self.assertEqual(rows[896]["queries"],2*r.SIZE)
        for key,step,err in [("signals",904,"ownership"),("clear",896,"ownership"),("crc",8,"wire"),
                              ("holds",904,"adapter"),("reads",8,"slot reads"),("queries",896,"invalidations")]:
            with self.subTest(key=key):
                rows[step][key]+=1
                with self.assertRaisesRegex(ValueError,err):
                    r.audit(rows,"S0N")
                rows[step][key]-=1

    def test_reference(self):
        rows=r.ref.read(r.d.EXP/"runs/P0R.csv.gz")
        r.audit(rows,"P0R")
        with self.assertRaisesRegex(ValueError,"ownership"):
            r.audit(rows,"P0N")

    def test_cadence(self):
        rows=r.ref.read(r.d.EXP/"runs/S1N.csv.gz")
        with self.assertRaisesRegex(ValueError,"paced clock"):
            r.audit(rows,"P1N")


if __name__=="__main__":
    unittest.main()
