import unittest

import range208_report as r


class RangeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path=r.d.EXP/"runs"

    def rows(self,stage,mode):
        start=128*stage
        return r.read(self.path/("0"+mode+".csv.gz"))[start:start+128]

    def test_dense_write_coverage(self):
        for mode in r.ARMS:
            part=self.rows(16,mode)
            r.audit(part,mode,16)
            self.assertEqual(part[0]["edits"],16384)
            self.assertEqual(part[0]["reads"],16384 if mode in "PW" else 0)

    def test_page_density(self):
        a=self.rows(11,"P")
        b=self.rows(12,"P")
        for k,part in enumerate((a,b),11): r.audit(part,"P",k)
        self.assertEqual(a[0]["reads"],512)
        self.assertEqual(b[0]["reads"],16384)
        b[0]["reads"]=a[0]["reads"]
        with self.assertRaisesRegex(ValueError,"scope"): r.audit(b,"P",12)

    def test_no_hoisting_over_transient(self):
        part=self.rows(15,"D")
        r.audit(part,"D",15)
        part[2]["v1"]=part[2]["v17"]
        with self.assertRaisesRegex(ValueError,"intermediate"): r.audit(part,"D",15)

    def test_raw_alias_invalidates_twice(self):
        part=self.rows(17,"W")
        r.audit(part,"W",17)
        self.assertEqual((part[0]["refreshes"],part[1]["refreshes"]),(3,2))
        part[1]["refreshes"]-=1
        with self.assertRaisesRegex(ValueError,"full rebuild"): r.audit(part,"W",17)

    def test_same_command_with_and_without_capability(self):
        a,b=(self.rows(k,"W") for k in (8,17))
        r.compare(a,b,"W",r.FIELDS+r.base.PREFIX+("route",))
        self.assertEqual(a[1]["reads"],4)
        self.assertEqual(b[1]["visits"],16384)
        b[1]["route"]+=1
        with self.assertRaisesRegex(ValueError,"route"): r.audit(b,"W",17)


if __name__=="__main__":
    unittest.main()
