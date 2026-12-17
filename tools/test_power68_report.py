import unittest

import power68_report as r
from power68_runs import EXP,JOBS,validate,h
from test_cross61_report import rebuild


class PowerTest(unittest.TestCase):
    def test_flags(self):
        j=JOBS[0]
        data=h.host.records(EXP/"runs"/(j+".csv.gz"))
        for arm in "PQBC":
            for key in ("empty","skipped","hits","mode","store"):
                rows=data.copy()
                i=next(i for i,t in enumerate(rows) if t["label"]==ord(arm) and t["made"])
                rows[i]=dict(rows[i])
                rows[i][key]+=1
                with self.assertRaises(ValueError):
                    validate(rows,j)

    def test_rebuild(self):
        rebuild(r.report,EXP,8,self)


if __name__=="__main__":
    unittest.main()
