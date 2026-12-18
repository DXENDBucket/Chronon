import unittest
import viewers185_report as r

BASE=r.d.EXP/"runs"


class Sharing(unittest.TestCase):
    def test_no_stale(self):
        rows=r.read(BASE/"0S.csv.gz")
        r.audit(rows,True)
        rows[912]["answer"]=rows[911]["answer"]
        with self.assertRaisesRegex(ValueError,"stale"): r.audit(rows,True)

    def test_intervals(self):
        rows=r.read(BASE/"0R.csv.gz")
        r.audit(rows,False)
        with self.assertRaisesRegex(ValueError,"work"): r.audit(rows,True)

    def test_capacity_is_not_a_spike(self):
        windows=[dict(wall=50000001) for _ in range(128)]
        self.assertTrue(r.capacity("test","1",windows)["sustained"])
        windows[0]["wall"]=40000000
        self.assertFalse(r.capacity("test","1",windows)["sustained"])


if __name__=="__main__":
    unittest.main()
