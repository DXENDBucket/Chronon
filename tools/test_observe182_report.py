import unittest
import observe182_report as r

BASE=r.d.EXP/"runs"


class Observations(unittest.TestCase):
    def test_order_and_release(self):
        for j in ("0LR","0HS"):
            rows=r.read(BASE/(j+".csv.gz"))
            r.audit(rows,j)
            for key,i in (("hash",512),("wave",688),("sent",2816),("production",1024),("shortcuts",1792)):
                rows[i][key]+=1
                with self.assertRaises(ValueError): r.audit(rows,j)
                rows[i][key]-=1

    def test_real_stock(self):
        self.assertEqual(r.disk(BASE,"0HS")["out"],295040)
        self.assertEqual(r.disk(BASE,"0LR")["physical"],16384)

    def test_debt(self):
        rows=r.read(BASE/"0HS.csv.gz")[:3]
        for r0,t in zip(rows,(70000000,70000000,1000000)): r0["wall"]=t
        result=r.summary("0HS","test","all",rows)
        self.assertEqual((result["peak_debt_ms"],result["end_debt_ms"]),(40,0))


if __name__=="__main__":
    unittest.main()
