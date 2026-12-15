"""Queue reconstruction and saturation checks for experiment 19."""
from pathlib import Path
import unittest

import queue_report as q


class QueueReportTest(unittest.TestCase):
    def test_half_open_and_out_of_order_completion(self):
        rows=[dict(request=t,done=d) for t,d in [(1,7),(2,4),(4,9)]]
        self.assertEqual(q.backlog(rows,0),(0,0))
        self.assertEqual(q.backlog(rows,4),(2,3))
        self.assertEqual(q.backlog(rows,7),(1,3))
        self.assertEqual(q.backlog(rows,9),(0,0))
        self.assertEqual(max(n for _,n in q.timeline(rows)),2)

    def test_growth_needs_count_age_and_continuity(self):
        points=[dict(prior=i*4,prior_age=i*2,first_request=i*10) for i in range(16)]
        timeline=[(i*10,1+i*4) for i in range(16)]
        self.assertEqual(q.growing(points,timeline),(48,24,33,1))
        self.assertEqual(q.growing(points,sorted([*timeline,(121,0)]))[-1],0)
        self.assertEqual(q.growing([dict(p,prior_age=1) for p in points],timeline)[-1],0)
        self.assertEqual(q.growing([dict(p,prior=min(p["prior"],16)) for p in points],timeline)[-1],0)

    def test_measured_window(self):
        folder=Path(__file__).resolve().parents[1]/"experiments/19/runs/0"
        ticks=q.read(folder/"ticks0.csv")
        io=q.read(folder/"writes0.csv")
        extra=[r for r in q.read(folder/"other.csv") if 300<=r["tick"]<396]
        rows,batches,window=q.analyze(ticks,io,extra,0,0)
        self.assertEqual(sum(r["completed_since_previous"] for r in rows),512)
        self.assertEqual(len(batches),16)
        self.assertEqual(rows[-1]["pending"],0)
        self.assertGreaterEqual(window["remaining_work"],window["work_bound"])
        for record,field,val in [(ticks[0],"blocked",1),(ticks[0],"left",1),
                                  (io[0],"x",io[1]["x"]),(io[0],"done",io[0]["enter"]-1),
                                  (io[0],"done",ticks[-1]["finish"]+1)]:
            old=record[field]
            record[field]=val
            with self.assertRaises(ValueError):
                q.validate(ticks,io,extra,0,0)
            record[field]=old


if __name__=="__main__":
    unittest.main()
