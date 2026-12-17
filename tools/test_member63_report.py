import unittest
import member63_report as r
from member63_runs import EXP,JAVA,inputs
from test_cross61_report import rebuild


class MembershipTest(unittest.TestCase):
    def test_corrupt(self):
        raw=next(inputs(EXP,JAVA,[]))[1]
        for k in ("hash","made","hits","wall_ns","arm","t","n"):
            rows=raw.copy()
            rows[47]=dict(rows[47],**{k:"0"})
            with self.subTest(column=k),self.assertRaises(ValueError):
                r.verify(rows)

    def test_oracle(self):
        self.assertEqual(r.oracle(2,"linear")[0],977)
        self.assertNotEqual(r.oracle(4096,"linear"),r.oracle(4096,"shuffled"))

    def test_rebuild(self):
        rebuild(r.report,EXP,3,self)


if __name__=="__main__":
    unittest.main()
