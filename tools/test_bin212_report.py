import unittest
import bin212_report as b


class PaidBins(unittest.TestCase):
    def test_activity(self):
        for j in ("0GI","0SI","0GQ","0SQ"):
            rows=b.read(b.d.EXP/("runs/"+j+".csv.gz"))
            b.audit(rows,j)
            for field in ("hash","sent","stateCalls","blocked","pick0","cells","payload","put1","coal"):
                with self.subTest(key=j,field=field):
                    rows[352][field]^=1
                    with self.assertRaises(ValueError):
                        b.audit(rows,j)
                    rows[352][field]^=1

    def test_wrong_layout(self):
        with self.assertRaises(ValueError):
            b.audit(b.read(b.d.EXP/"runs/1GI.csv.gz"),"1SI")
        with self.assertRaises(ValueError):
            b.audit(b.read(b.d.EXP/"runs/1SQ.csv.gz"),"1SI")


if __name__=="__main__":
    unittest.main()
