import unittest

import cursor71_report as r
import cursor71_runs as d
from test_cross61_report import rebuild


class CursorTest(unittest.TestCase):
    def test_bad_trace(self):
        j,raw=next(r.inputs(d.EXP,d.JAVA,[d.DRIVER],extra=[d.CORE]))
        for i,key in ((3,"seen"),(4,"first"),(8,"hash"),(1,"commits")):
            data=raw.copy()
            data[i]=dict(data[i])
            data[i][key]="-1"
            with self.assertRaises(ValueError):
                r.verify(j,data)

    def test_rebuild(self):
        rebuild(r.report,d.EXP,2,self)


if __name__=="__main__":
    unittest.main()
