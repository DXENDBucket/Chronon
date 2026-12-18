import unittest
from test_blast158_report import table
import sustain168_report as r


class DeepSupply(unittest.TestCase):
    def test_disk(self):
        data=table(r.d.EXP,"final")
        for j in r.d.JOBS:
            self.assertEqual(sum(int(t["product"]) for t in data if t["job"]==j),94371840)
        self.assertEqual(len(table(r.d.EXP,"saves")),4)
        for t in table(r.d.EXP,"mutations"):
            self.assertEqual(int(t["added"]),23*61440*64)
            self.assertEqual(int(t["logical165"]),24*61440)
            self.assertEqual(int(t["offers"]),23*(1 if t["job"].endswith("C") else 61440))

    def test_final_transfer(self):
        j="0A168C"
        rows=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        rows[12280]["logical165"]=0
        with self.assertRaisesRegex(ValueError,"refill"):
            list(r.d.annotate(rows,r.d.JOBS[j]))


if __name__=="__main__":
    unittest.main()
