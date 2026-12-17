import unittest

import persist85_report as r
from persist85_runs import EXP, STEPS
from test_cross61_report import rebuild


class SaveTest(unittest.TestCase):
    def test_model(self):
        rows=r.pressure(EXP/"runs/fast85.csv")
        for key in r.expected(23):
            with self.subTest(key=key):
                saved={t:r.expected(t) for t in STEPS}
                saved[23][key]+=1
                with self.assertRaises(ValueError):
                    r.verify(rows,"fast85",saved)
                self.assertEqual(r.verify(rows,"missing85",saved)[3]["matches"],0)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
