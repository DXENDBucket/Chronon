import unittest

import pull66_report as r
from pull66_runs import EXP,JOBS,validate,h
from test_cross61_report import rebuild


class PullTest(unittest.TestCase):
    def test_flags(self):
        j=JOBS[0]
        data=h.host.records(EXP/"runs"/(j+".csv.gz"))
        for arm in "PQBC":
            for key in ("empty","skipped"):
                rows=data.copy()
                i=next(i for i,t in enumerate(rows) if t["label"]==ord(arm))
                rows[i]=dict(rows[i])
                rows[i][key]+=1
                with self.assertRaises(ValueError):
                    validate(rows,j)

    def test_rebuild(self):
        rebuild(r.report,EXP,8,self)


if __name__=="__main__":
    unittest.main()
