import gzip
import unittest
import borrow141_report as r


class Checkpoints(unittest.TestCase):
    def test_wrong_slot(self):
        for arm in "PC":
            raw=(r.d.EXP/"boundary"/f"0A141{arm}.dat").read_bytes()
            rows=list(r.boundaries(raw))
            self.assertEqual([i["units"] for i in rows],[65,64,67,66,66,67,128])
            wrong=gzip.decompress(raw).replace(b"minecraft:stone",b"minecraft:wheat",1)
            with self.assertRaisesRegex(ValueError,"snapshot"):
                list(r.boundaries(gzip.compress(wrong)))

    def test_mid_delivery(self):
        for j,c,rows,*_ in r.history.read(r.d.EXP,r.prior.driver(r.d)):
            r.verify(rows,c,j.endswith("C"),True)
            rows[544]["products"]+=1
            with self.assertRaisesRegex(ValueError,"publication"):
                r.verify(rows,c,j.endswith("C"),True)


if __name__=="__main__":
    unittest.main()
