import unittest

import off92_report as r
from off92_runs import EXP,JOBS,h,annotated
from test_cross61_report import rebuild


class Round92Test(unittest.TestCase):
    def test_spoof(self):
        job=JOBS[1]
        rows=h.host.records(EXP/"runs"/(job+".csv.gz"))
        for step,k in ((0,"pipe"),(120,"order"),(240,"levels"),(480,"raw"),(504,"made"),(520,"empty")):
            with self.subTest(step=step):
                data=rows.copy()
                data[step]=dict(rows[step])
                data[step][k]+=1
                with self.assertRaises(ValueError):
                    list(annotated(data,job))

    def test_no_sampling(self):
        m,data=r.read(EXP)
        first=JOBS[0]
        rows,probes=data[first]
        probes[3]["enabled"]=1
        with self.assertRaises(ValueError):
            r.analyze(m,data)
        probes[3]["enabled"]=0
        stage,w,c=r.measure(first,rows,61440,121,481)
        self.assertEqual(len(c),45)
        self.assertEqual(sum(t["span_ns"] for t in w),rows[481]["begin_ns"]-rows[121]["begin_ns"])
        self.assertEqual(c[-1]["span_ns"],rows[488]["begin_ns"]-rows[480]["begin_ns"])

    def test_rebuild(self):
        rebuild(r.report,EXP,6,self)


if __name__=="__main__":
    unittest.main()
