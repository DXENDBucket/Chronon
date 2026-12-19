import unittest
import line205_report as l


class Jfr(unittest.TestCase):
    def test_nested(self):
        self.assertEqual(l.duration([(25,30),(5,11),(8,12),(22,28),(6,8)]),15)
        self.assertEqual(l.duration([]),0)

    def test_tail(self):
        path=l.d.EXP/"runs"
        rows=l.read(path/"0S.csv.gz")
        l.audit(rows,"0S")
        for key in ("coal","checks","hash","seq"):
            with self.subTest(key=key):
                rows[2392][key]^=1
                with self.assertRaises(ValueError):
                    l.audit(rows,"0S")
                rows[2392][key]^=1
        with self.assertRaises(ValueError):
            list(l.intervals(path/"0P-jfr.csv.gz",rows))


if __name__=="__main__":
    unittest.main()
