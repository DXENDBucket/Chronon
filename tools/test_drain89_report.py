import unittest

import drain89_report as r
from drain89_runs import EXP,JOBS,h,annotated
from test_cross61_report import rebuild


class RawTest(unittest.TestCase):
    def test_pulses(self):
        job=JOBS[1]
        rows=h.host.records(EXP/"runs"/(job+".csv.gz"))
        for i,k in ((0,"via"),(176,"via"),(184,"via"),(0,"pipe"),(8,"raw"),(184,"pipe"),(0,"empty"),(8,"skipped"),(16,"made"),(184,"empty"),(192,"order")):
            data=rows.copy()
            data[i]=dict(data[i])
            data[i][k]+=1
            with self.assertRaises(ValueError):
                list(annotated(data,job))

    def test_rebuild(self):
        rebuild(r.report,EXP,9,self)


if __name__=="__main__":
    unittest.main()
