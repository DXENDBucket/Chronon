import unittest

import fuse201_report as r


class Fusion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base=r.d.EXP/"runs"
        cls.rows=r.read(cls.base/"0D.csv.gz")
        r.audit(cls.rows,"D",0)

    def test_restored_threshold_is_not_the_intermediate(self):
        rows=[row.copy() for row in self.rows]
        self.assertNotEqual(rows[128]["v1"],rows[128]["v17"])
        rows[128]["v17"]=rows[128]["v1"]
        with self.assertRaisesRegex(ValueError,"reader result at 129"):
            r.audit(rows,"D",0)

    def test_opaque_barriers_are_real(self):
        rows=[row.copy() for row in self.rows]
        self.assertEqual(rows[895]["refreshes"],0)
        self.assertEqual(rows[896]["refreshes"],2)
        rows[896]["refreshes"]=1
        with self.assertRaisesRegex(ValueError,"work"):
            r.audit(rows,"D",0)

    def test_intra_module_and_joint_scopes(self):
        a=r.read(self.base/"0L.csv.gz")
        b=r.read(self.base/"0J.csv.gz")
        r.compare(a,b,"J",r.FIELDS+r.PREFIX)
        self.assertEqual((a[128]["folds"],b[128]["folds"]),(50,18))
        with self.assertRaisesRegex(ValueError,"work"): r.audit(a,"J",0)

    def test_resume_rebuilds_and_pays_once(self):
        rows=r.read(self.base/"coldD.csv.gz")
        r.audit(rows,"D",512)
        r.compare(self.rows[512:],rows,"suffix",r.FIELDS+r.PREFIX)
        self.assertEqual((rows[0]["sent"],rows[0]["refreshes"]),(1024,1))
        rows[0]["sent"]=0
        with self.assertRaisesRegex(ValueError,"tick 513 sent"):
            r.compare(self.rows[512:],rows,"suffix",r.FIELDS)

    def test_all_prefixes_reassemble(self):
        for pulse in range(128):
            fan=r.FANS[pulse//16]
            values=r.prefix(pulse,fan)
            answer=0
            for v in range(fan):
                value=values[v] if v<18 else values[2+(v-2)%16]
                answer=(answer*1000003+value+v)&r.MASK
            self.assertEqual((r.signed(answer),values[1]),r.host.expected(pulse,pulse//16))


if __name__=="__main__":
    unittest.main()
