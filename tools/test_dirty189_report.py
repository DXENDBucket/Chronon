import unittest

import dirty189_report as r


class Invalidations(unittest.TestCase):
    def test_transient(self):
        for scene in range(3,8):
            pulse=16*scene
            full,mid=r.expected(pulse,scene)
            self.assertNotEqual(full,r.digest(pulse,3))
            self.assertNotEqual(mid,r.expected(pulse,1)[1])
        self.assertEqual(r.expected(120,3),r.expected(120,7))
        self.assertNotEqual(r.expected(77,4),r.expected(77,5))

    def test_stale_cache(self):
        rows=r.read(r.d.EXP/"runs/0I.csv.gz")
        r.audit(rows,"I")
        i=3*128
        rows[i]["intermediate"]=r.expected(i//8,1)[1]
        with self.assertRaisesRegex(ValueError,"observation 384"): r.audit(rows,"I")

    def test_opaque_requires_full_refresh(self):
        rows=r.read(r.d.EXP/"runs/0D.csv.gz")
        r.audit(rows,"D")
        self.assertEqual(rows[896]["queries"],2*r.SIZE)
        rows[896]["queries"]=0
        with self.assertRaisesRegex(ValueError,"invalidations"): r.audit(rows,"D")

    def test_balanced_orders(self):
        groups=[r.d.JOBS[i:i+4] for i in range(0,16,4)]
        orders=["".join(j[-1] for j in g) for g in groups]
        self.assertTrue(all(len(set(column))==4 for column in zip(*orders)))
        self.assertEqual(len({s[i:i+2] for s in orders for i in range(3)}),12)


if __name__=="__main__":
    unittest.main()
