import unittest
import itertools

import replay187_report as r


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=r.read(r.d.EXP/"runs"/"0F.csv.gz")

    def test_first_affected_tick(self):
        real=r.read(r.ref.d.EXP/"runs"/"0S.csv.gz")
        rows=[row.copy() for row in self.raw[:r.CUT]]
        r.compare(real,rows,"F")
        rows[8]["hash"]=rows[0]["hash"]
        with self.assertRaisesRegex(ValueError,"F tick 9 hash"): r.compare(real,rows,"F")

    def test_stale_after_barrier(self):
        rows=[row.copy() for row in self.raw]
        r.audit(rows,"F")
        i=12*r.BLOCK
        rows[i]["answer"]=rows[i+1]["answer"]
        with self.assertRaisesRegex(ValueError,"stale"): r.audit(rows,"F")

    def test_same_endpoint_different_side_effects(self):
        # Nine transitions and a single one have the same final inventory, not the same trace.
        a,b=r.external(13,0),r.external(14,0)
        self.assertEqual((a[1],a[3]),(b[1],b[3]))
        self.assertNotEqual(a[2],b[2])
        self.assertEqual(9*a[0],b[0])
        rows=[row.copy() for row in self.raw]
        rows[14*r.BLOCK]["order"]=a[2]
        with self.assertRaisesRegex(ValueError,"external write"): r.audit(rows,"F")

    def test_account_for_reads_and_image(self):
        rows=[row.copy() for row in self.raw]
        with self.assertRaisesRegex(ValueError,"slot operations"): r.audit(rows,"S")
        rows[0]["checksum"]^=1
        with self.assertRaisesRegex(ValueError,"published"): r.audit(rows,"F")

    def test_reversed_order(self):
        order=r.d.JOBS+r.mirror.JOBS
        self.assertEqual(set(itertools.permutations("SIF")),
                         {tuple(j[-1] for j in order if j.startswith(str(p))) for p in range(6)})

    def test_sub_resolution(self):
        batch=[row.copy() for row in self.raw[:r.BLOCK]]
        cost=dict(stage=0,cpu=0,alloc=0,heap=1)
        batch[1]["wall"]=0
        report=r.timing("0F",0,batch,cost)
        self.assertGreater(report["zero_ticks"],0)
        self.assertGreaterEqual(report["span_us"],report["mean_us"])
        for row in batch: row["wall"]=0
        with self.assertRaisesRegex(ValueError,"cost"): r.timing("0F",0,batch,cost)


if __name__=="__main__":
    unittest.main()
