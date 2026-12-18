import unittest
import scale147_report as r


class Matched(unittest.TestCase):
    def test_exclusions(self):
        for field in ("encodes","possible","added","saves"):
            self.assertFalse(r.clean(dict({"encodes":0,"possible":0,"added":0,"saves":0},**{field:1})))

    def test_intersection(self):
        row=dict(step=0,made=1,added=0,order=1,possible=0,encodes=0,saves=0)
        a=[dict(row,possible=i%2) for i in range(880)]
        b=[dict(row,encodes=1-i%2) for i in range(880)]
        with self.assertRaisesRegex(ValueError,"intersection"):
            list(r.paired("x",a,b))
        a[1]["order"]=7
        with self.assertRaisesRegex(ValueError,"step"):
            list(r.paired("x",a,b))

    def test_rolling_peak(self):
        rows=[dict(step=i,wall_ns=i*1000000,blocks_ns=1,encode_ns=0,
                   encodes=0,possible=0,made=int(i%8==0)) for i in range(21)]
        peak=r.busiest("j",rows)
        self.assertEqual((peak["first"],peak["last"],peak["work_ms"],peak["peak_step"]),(1,20,210,20))

    def test_coverage(self):
        import csv
        with (r.d.EXP/"matched.csv").open() as f:
            data=list(csv.DictReader(f))
        self.assertEqual(len(data),6)
        for p,c in zip(data[::2],data[1::2]):
            self.assertEqual((p["ticks"],p["pair"]),(c["ticks"],c["pair"]))
            self.assertTrue(0<int(p["ticks"])<110)


if __name__=="__main__":
    unittest.main()
