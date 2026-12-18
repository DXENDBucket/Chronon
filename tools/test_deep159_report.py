import unittest
from test_blast158_report import table,audit_case
import deep159_report as r


class Deep(unittest.TestCase):
    def test_disk(self):
        cells=table(r.d.EXP,"final")
        self.assertEqual(len(cells),32)
        for j in r.d.JOBS:
            arm=[t for t in cells if t["job"]==j]
            self.assertEqual({int(t["chunk"]) for t in arm},set(r.depth.previous.d.SLOTS))
            self.assertEqual(sum(int(t["slots"]) for t in arm),61440*24)
            self.assertEqual(sum(int(t["product"]) for t in arm),61440*24*64)
        with self.assertRaisesRegex(ValueError,"coordinates"):
            r.depth.previous.disk((r.d.EXP/"final/0A159C-99.bin").read_bytes(),98)

    def test_stages(self):
        self.assertEqual(len(table(r.d.EXP,"layers")),48)
        for job in r.d.JOBS:
            saves=[row for row in table(r.d.EXP,"saves") if row["job"]==job]
            self.assertEqual(len(saves),2)
            for row in saves:
                self.assertLessEqual(float(row["last_callback_ms"]),float(row["barrier_ms"]))
        audit_case(self,r.d,"0A159C")


if __name__=="__main__":
    unittest.main()
