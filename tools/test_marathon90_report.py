import unittest

import marathon90_report as r
from marathon90_runs import EXP,JOBS,h,annotated
from test_cross61_report import rebuild


class FullTest(unittest.TestCase):
    def test_boundary(self):
        self.assertEqual(r.a._status([False]*9),"within")
        self.assertEqual(r.a._status([True,True,False]*3),"mixed")
        self.assertEqual(r.a._status([False]*6+[True]*3),"sustained")
        self.assertEqual(sum(b-a for a,b in r.a.WINDOWS),521)

    def test_witness(self):
        job=JOBS[1]
        rows=h.host.records(EXP/"runs"/(job+".csv.gz"))
        for i,k in ((8,"raw"),(480,"pipe"),(504,"made"),(512,"empty"),(520,"order"),(520,"raw")):
            data=rows.copy()
            data[i]=dict(data[i])
            data[i][k]+=1
            with self.assertRaises(ValueError):
                list(annotated(data,job))

    def test_rebuild(self):
        rebuild(r.report,EXP,10,self)

    def test_warmup(self):
        job=JOBS[1]
        ticks=h.host.records(EXP/"runs"/(job+".csv.gz"))
        rows=list(annotated(ticks,job))
        gauges=r.r.pressure(EXP/"runs"/(job+"-pressure.csv"))
        _,windows,_,balances=r.a._stage(job,rows,gauges)
        debt=r.r.debt(rows[:121],0)[0]
        self.assertEqual(balances[121],debt)
        self.assertEqual(windows[2]["debt_start_us"],r.r.old.micro(debt))
        self.assertEqual(windows[2]["debt_start_us"],windows[1]["debt_end_us"])
        self.assertEqual(r.r.debt([{"wall_ns":40_000_000}],12_000_000)[0],2_000_000)


if __name__=="__main__":
    unittest.main()
