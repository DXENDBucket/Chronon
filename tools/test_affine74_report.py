import unittest

import affine74_report as r
import affine74_runs as d
from test_cross61_report import rebuild


class AffineTest(unittest.TestCase):
    def test_mask(self):
        j,raw=next(r.inputs(d.EXP,d.JAVA,[d.DRIVER]))
        for k in ("hash","scenario","t","table_ns"):
            data=raw.copy()
            data[1]=dict(raw[1])
            data[1][k]="-1"
            with self.assertRaises(ValueError):
                r.verify(j,data)

    def test_rebuild(self):
        rebuild(r.report,d.EXP,3,self)


if __name__=="__main__":
    unittest.main()
