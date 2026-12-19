from pathlib import Path
import unittest
import grid218_report as r

PATH=r.d.lab.ROOT/"experiments/218/runs"


class PowerAndTicks(unittest.TestCase):
    def test_split(self):
        for j in ("0V","1W","0O"):
            for cold in (False,True):
                with self.subTest(job=j,cold=cold):
                    rows,spans,stock,requests=r.one(PATH,j,cold)
                    self.assertEqual(stock["physical"],40960*int(cold))
                    self.assertEqual(stock["native"],40960*int(not cold))
                    self.assertEqual(len(requests),26*int(cold and j=="0O"))
                    self.assertEqual(len(spans),768)

    def test_observable(self):
        for cold in (False,True):
            expected=list(r.expected(cold))
            self.assertEqual(len(expected),41472 if cold else 0)
            for j in ("0V","0W","0O"):
                self.assertEqual(r.callbacks(PATH,r.d.key(j,cold)),expected)

    def test_charge(self):
        rows=r.read(PATH/"0WGI.csv.gz")
        for field in ("enabled","burned","lit","cut","stored","draw"):
            with self.subTest(field=field):
                rows[128][field]+=1
                with self.assertRaises(ValueError):
                    list(r.audit(rows,False,True))
                rows[128][field]-=1

    def test_queue(self):
        rows=r.read(PATH/"0VGQ.csv.gz")
        rows[60]["converted"]+=1
        with self.assertRaisesRegex(ValueError,"replacement"):
            list(r.audit(rows,True,False))

    def test_coverage(self):
        self.assertEqual(set(r.d.supplier(i) for i in range(512)),set(range(512)))
        for i in range(512):
            x=i
            for _ in range(3):
                x=r.d.supplier(x)
                self.assertNotEqual(x,i)
            self.assertEqual(r.d.supplier(x),i)


if __name__=="__main__":
    unittest.main()
