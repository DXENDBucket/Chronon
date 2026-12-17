import unittest

import sampler91_report as r
from sampler91_runs import EXP,JOBS,h,annotated
from test_cross61_report import rebuild


def read(index):
    job=JOBS[index]
    rows=list(annotated(h.host.records(EXP/"runs"/(job+".csv.gz")),job))
    return job,rows,r.pressure(EXP/"runs"/(job+"-pressure.csv"))


class SamplingTest(unittest.TestCase):
    def test_history(self):
        rows=r.historical()
        both={v["kind"]:v for v in rows if v["exp"]=="82+84+87+89"}
        self.assertEqual(both["other"]["n"],2808)
        self.assertEqual(both["boundary"]["n"],48)
        self.assertAlmostEqual(both["boundary"]["median_ms"],132.92845,places=5)
        self.assertEqual(both["boundary"]["over90"],48)

    def test_partition(self):
        for i in (0,1):
            job,rows,gauges=read(i)
            _,windows,edges=r.stage(rows,gauges,job)
            self.assertEqual(sum(w["span_ns"] for w in windows),
                             rows[481]["begin_ns"]-rows[121]["begin_ns"])
            self.assertEqual(len(edges),8)
            for e in edges:
                self.assertEqual(e["gap_ns"],e["finish_ns"]+e["reset_ns"]+e["remainder_ns"])
            phase=r.phase(job,rows,edges)
            self.assertEqual(phase[0]["span_us"],0)
            self.assertAlmostEqual(phase[40]["span_us"],
                                   (rows[480]["begin_ns"]-rows[160]["begin_ns"])/8000,places=2)

    def test_mode_and_dropped_time(self):
        for i in (0,1):
            job,rows,gauges=read(i)
            with self.assertRaises(ValueError):
                r.stage(rows,gauges,job[:-1]+("C" if i==0 else "P"))
            gauges[3]["begin_reset"]=gauges[2]["end_finish"]-1
            with self.assertRaises(ValueError):
                r.stage(rows,gauges,job)

    def test_rebuild(self):
        rebuild(r.report,EXP,9,self)


if __name__=="__main__":
    unittest.main()
