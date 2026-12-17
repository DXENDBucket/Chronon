import unittest

import restore130_report as r


class Expansion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=[]
        for job in r.d.JOBS[:2]:
            raw=r.d.drift.h.host.records(r.d.EXP/"runs"/(job+".csv.gz"))
            cls.rows.append(list(r.d.annotated(raw,job)))

    def test_equal(self):
        r.same(*self.rows)

    def test_lost_work(self):
        p,c=self.rows
        for name in ("order","made","pending","dirty","turns","bulk"):
            for i in (127,128,527):
                with self.subTest(name=name,step=i):
                    rows=list(c)
                    rows[i]={**c[i],name:c[i][name]+1}
                    with self.assertRaisesRegex(ValueError,"step "+str(i)):
                        r.same(p,rows)

    def test_short(self):
        p,c=self.rows
        with self.assertRaises(ValueError):
            r.same(p,c[:-1])


if __name__=="__main__":
    unittest.main()
