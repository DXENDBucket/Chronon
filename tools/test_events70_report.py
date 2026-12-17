import unittest

import events70_report as r
import events70_runs as d
from test_cross61_report import rebuild


class EventsTest(unittest.TestCase):
    def test_trace(self):
        job,raw=next(r.inputs(d.EXP,d.JAVA,[d.DRIVER]))
        for k in ("hash","arm","block","fanout","t","n"):
            data=raw.copy()
            data[-1]=dict(data[-1])
            data[-1][k]=str(int(data[-1][k])+1)
            with self.assertRaises(ValueError):
                r.verify(job,data)

    def test_rebuild(self):
        rebuild(r.report,d.EXP,3,self)


if __name__=="__main__":
    unittest.main()
