import unittest
import cargo133_report as r


class Cargo(unittest.TestCase):
    def test_exclusions(self):
        d=r.d
        j="0A133C"
        c=d.JOBS[j]
        base=d.direct.base
        rows=list(base.annotate(base.h.host.records(d.EXP/"runs"/(j+"-ticks.csv.gz")),c))
        r.verify(rows,c,"C")
        self.assertEqual(sum(t["cycled"] for t in rows),61*c[0])
        for k in (8,16,496,504,512,520):
            copy=list(rows)
            copy[k]={**copy[k],"cycled":c[0]-copy[k]["cycled"]}
            with self.assertRaisesRegex(ValueError,"reuse"):
                r.verify(copy,c,"C")


if __name__=="__main__":
    unittest.main()
