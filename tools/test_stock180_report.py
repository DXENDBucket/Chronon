import unittest

import stock180_report as r

BASE=r.d.EXP/"runs"


class Stock(unittest.TestCase):
    def test_stock(self):
        for j,count in zip(r.d.JOBS,(2,3,0)):
            self.assertEqual(r.ledger(BASE,j)["debits"],count)
            self.assertEqual(r.physical(BASE,j,count),128 if j=="active" else 192)
        with self.assertRaisesRegex(ValueError,"stone conservation"):
            r.physical(BASE,"resume",4)

    def test_observer(self):
        for j in r.d.JOBS:
            lines=(BASE/(j+".txt")).read_text().splitlines()
            r.audit(lines,j)
            k=next(i for i,x in enumerate(lines) if x.startswith("LIVE port="))
            with self.assertRaisesRegex(ValueError,"attempt"):
                r.audit(lines[:k]+[lines[k].replace(",-",",")]+lines[k+1:],j)


if __name__=="__main__":
    unittest.main()
