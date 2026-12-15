"""Sanity and negative controls for isolated region replay."""
from pathlib import Path
import unittest
import pipeline_report as p


class TestReplay(unittest.TestCase):
    def test_order(self):
        for f in range(4):
            order=list(p.order(f))
            self.assertEqual(len(order),27)
            self.assertEqual([m for _,_,m in order[:3]],[0,1,2])
            self.assertEqual([(s,m) for s,_,m in order[3:15]],
                             [(s,m) for s,_,m in reversed(order[15:])])
            self.assertEqual(len(set(order)),27)

    def test_peak(self):
        r=[dict(a=x,b=y,n=n) for x,y,n in [(0,5,20),(4,7,10),(5,6,25)]]
        self.assertEqual(p.peak(r,"a","b"),2)
        self.assertEqual(p.peak(r,"a","b","n"),35)

    def test_replay(self):
        folder=Path(__file__).resolve().parents[1]/"experiments/21/runs/0"
        run=p.read(folder/"runs.csv")[5]
        rows=[r for r in p.read(folder/"timings.csv") if r["id"]==5]
        trace=p.q.trace(0,32)
        s,b,lat=p.analyze(0,run,rows,trace)
        self.assertEqual((len(b),len(lat)),(12,384))
        self.assertEqual(s["tail"],lat[-1])
        for rec,key,v in [(run,"sync","false"),(rows[0],"seq",2),(rows[0],"due",1000),
                          (rows[1],"x",999),(rows[0],"capacity",1),
                          (rows[0],"ready",rows[0]["commit"]+1),(rows[0],"done",rows[1]["commit"]+1),
                          (rows[-1],"done",s["elapsed"]+1)]:
            old=rec[key]
            rec[key]=v
            with self.assertRaises(ValueError):
                p.analyze(0,run,rows,trace)
            rec[key]=old

    def test_payload_stability(self):
        folder=Path(__file__).resolve().parents[1]/"experiments/21/runs"
        series=list(p.measure(folder,0))
        self.assertEqual(len(series),27)
        self.assertEqual(len({s["digest"] for s,_,_ in series if s["scene"] in (0,40)}),1)


if __name__=="__main__":
    unittest.main()
