import unittest
import bank184_report as r

BASE=r.d.EXP/"runs"


class DenseBanks(unittest.TestCase):
    def test_releases(self):
        rows=r.read(BASE/"0D.csv.gz")
        r.audit(rows)
        rows[-8]["delivered"]-=1
        with self.assertRaisesRegex(ValueError,"stock"): r.audit(rows)

    def test_terminal(self):
        cuts=[]
        for arm in ("D","P"):
            cuts.append(r.unpack(BASE/("0"+arm+".dat"),arm=="D")[:2])
        self.assertEqual(cuts[0],cuts[1])
        self.assertEqual(cuts[0],((255,4546560,4546560),{}))

    def test_rollover(self):
        self.assertEqual(len(r.active(r.group(255))),512)
        self.assertEqual(len(r.active(r.group(256))),8192)
        self.assertFalse(r.active(r.group(512)) & r.active(r.group(513)))
        self.assertEqual(len(r.active(r.group(799))),0)


if __name__=="__main__":
    unittest.main()
