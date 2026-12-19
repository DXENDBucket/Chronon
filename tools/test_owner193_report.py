import unittest

import owner193_report as r


class Ownership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=r.read(r.drive.EXP/"runs"/"0B.csv.gz")
        r.audit(cls.rows,"B",0)

    def test_round_trip_is_observable(self):
        real=r.read(r.host.d.EXP/"runs"/"0I.csv.gz")
        sim=[row.copy() for row in self.rows[:r.CUT]]
        r.compare(real,sim,"B",r.FIELDS)
        sim[384]["intermediate"]=r.host.digest(48,2)
        with self.assertRaisesRegex(ValueError,"385 intermediate"):
            r.compare(real,sim,"B",r.FIELDS)

    def test_opaque_cost(self):
        rows=[row.copy() for row in self.rows]
        rows[7*r.BLOCK]["validated"]-=27
        with self.assertRaisesRegex(ValueError,"materialization"):
            r.audit(rows,"B",0)

    def test_slot_address_is_observable(self):
        rows=[row.copy() for row in self.rows]
        i=9*r.BLOCK
        self.assertEqual(rows[i]["answer"],rows[i+1]["answer"])
        self.assertNotEqual(rows[i]["slot_order"],rows[i+1]["slot_order"])
        rows[i]["slot_order"]=rows[i+1]["slot_order"]
        with self.assertRaisesRegex(ValueError,"tagged slot"):
            r.audit(rows,"B",0)

    def test_escape_blocks_reuse(self):
        rows=[row.copy() for row in self.rows]
        rows[-1]["queries"]-=r.SIZE
        with self.assertRaisesRegex(ValueError,"read volume"):
            r.audit(rows,"B",0)

    def test_recovered_suffix_preserves_pending(self):
        cold=r.read(r.drive.EXP/"runs"/"512B.csv.gz")
        r.compare(self.rows[512:],cold,"512B",r.ORACLE)
        r.audit(cold,"B",512)
        self.assertEqual(cold[0]["sent"],1024)
        cold[0]["sent"]=0
        with self.assertRaisesRegex(ValueError,"513 sent"):
            r.compare(self.rows[512:],cold,"512B",r.ORACLE)


if __name__=="__main__":
    unittest.main()
