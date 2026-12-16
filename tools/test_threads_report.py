"""Host trial integrity, balanced comparisons, and wall-clock overlap bounds."""
from itertools import permutations
from pathlib import Path
import unittest

import threads_report as m

RUNS=Path(__file__).resolve().parents[1]/"experiments/23/runs"


class ThreadsTest(unittest.TestCase):
    def test_schedule(self):
        grid=[[m.plan(f,p) for p in range(6)] for f in range(m.FORKS)]
        for row in grid:
            self.assertCountEqual(row,[(s,i) for s in (40,-24) for i in range(3)])
        for column in zip(*grid):
            self.assertCountEqual(column,grid[0])
        for size in m.SIZES:
            self.assertCountEqual([tuple(n for s,n in row if s==size) for row in grid],list(permutations(range(3))))

    def test_slot_accounting(self):
        p=dict(threads=2,used=10,offered=16,high=8,merged=0,full=2,oversized=1,invalid=2,rejected=1,packed=123)
        m.validate_slots(p,16,234)
        for key,bad in (("threads",0),("threads",3),("used",9),("high",49),("merged",1),("packed",235),("full",-1)):
            with self.assertRaises(ValueError):
                m.validate_slots({**p,key:bad},16,234)

    def test_coverage(self):
        rows=m.read_cost(RUNS/"0/prep.csv")[:9]
        m.guards(rows)
        for i,key,bad in ((0,"used",1),(3,"full",0),(4,"invalid",0),(5,"merged",2046),(7,"rejected",0),
                          (8,"offered",2),(8,"high",2),(8,"threads",1)):
            broken=[r.copy() for r in rows]
            broken[i][key]=bad
            with self.assertRaises(ValueError):
                m.guards(broken)

    def test_overlap(self):
        # Both writes straddle a tick boundary. The middle gap can hide at most 4 ns.
        w=[dict(file_start=7,file_stop=12),dict(file_start=16,file_stop=23)]
        t=dict(begin=10,finish=20,wall=10,compress=8)
        self.assertEqual(m.overlap(t,w),dict(region_overlap=6,longest_overlap=4,overlap_floor=4))
        self.assertEqual(m.overlap({**t,"compress":1},w)["overlap_floor"],0)
        self.assertEqual(m.overlap(t,[])["region_overlap"],0)

    def test_recorded(self):
        samples=list(m.measure(RUNS,0))
        self.assertEqual(len(samples),6)
        for ticks,batches,w,_ in samples:
            self.assertEqual(sum(t["completed_since_previous"] for t in ticks),w["writes"])
            self.assertEqual(ticks[-1]["pending"],0)
            self.assertEqual(w["elapsed"],ticks[11]["finish"]-ticks[0]["begin"]+w["tail"])
            self.assertEqual(sum(b["width"] for b in batches),w["writes"])
            self.assertEqual(sum(b["before"]+b["region"]+b["after"] for b in batches),w["worker"])
            self.assertLessEqual(sum(t["region_overlap"] for t in ticks),w["region"])
        path=RUNS/"0"
        ticks=m.read(path/"ticks1.csv")
        writes=m.read(path/"writes1.csv")
        bg=[r for r in m.read(path/"other.csv") if 510<=r["tick"]<582]
        prep=m.read_cost(path/"prep.csv")[10]
        for rec,key,bad in ((ticks[0],"left",1),(ticks[0],"blocked",1),(ticks[0],"gc_ms",-1),
                            (writes[0],"done",ticks[-1]["finish"]+1),(writes[0],"zlib",0),(prep,"threads",1),
                            (prep,"used",0),(writes[0],"x",1000),(writes[0],"offer_end",writes[0]["enter"]+1),
                            (writes[0],"offer_cpu",-1),(writes[0],"file_stop",writes[0]["leave"]+1)):
            old=rec[key]
            rec[key]=bad
            with self.assertRaises(ValueError):
                m.analyze(ticks,writes,bg,0,1,prep)
            rec[key]=old

    def test_stages(self):
        records=[]
        for size in m.SIZES:
            for mode in range(3):
                for row in range(m.FORKS*m.COUNT):
                    n=8 if size<0 and row%2 else 40
                    records.append(dict(size=size,threads=mode,width=n,wall=100,prior=0,
                                        **{k:n*n for k in m.STAGES}))
        groups=m.stages(records)
        self.assertEqual(len(groups),9)
        for r in groups:
            self.assertEqual(r["latency"],r["width"]*len(m.STAGES))
            self.assertEqual(r["requests"],r["width"]*r["batches"])
        with self.assertRaises(ValueError):
            m.stages(records[1:])

    def test_comparisons(self):
        table=[dict(fork=f,size=n,phase=p,threads=mode,**{k:12-mode for k in m.METRICS})
               for f in range(m.FORKS) for p in range(6) for n,mode in (m.plan(f,p),)]
        pairs=m.compare(table)
        self.assertEqual(len(pairs),36)
        self.assertTrue(all(r["elapsed"]==r["after"]-r["before"] for r in pairs))
        pairs[0]["elapsed"]=601
        first=m.sensitivity(pairs)[0]
        self.assertEqual((first["median"],first["mean"],first["min_drop_one"]),(1,101,1))
        with self.assertRaises(ValueError):
            m.compare(table[1:])
        with self.assertRaises(ValueError):
            m.sensitivity(pairs[1:])


if __name__=="__main__":
    unittest.main()
