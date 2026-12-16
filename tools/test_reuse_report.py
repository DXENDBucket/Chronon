"""Balance, equivalence guards and timing attribution for continuous palette reuse."""
from pathlib import Path
import shutil
import tempfile
import unittest
import reuse_report as m

RUNS=Path(__file__).resolve().parents[1]/"experiments/24/runs"


class ReuseTest(unittest.TestCase):
    def test_schedule(self):
        for p in range(4):
            self.assertEqual(sum(m.mode(f,p) for f in range(6)),3)
            for f in range(0,6,2):
                self.assertEqual(m.mode(f,p)+m.mode(f+1,p),1)
        for order in m.ORDERS:
            self.assertIn(order,("0110","1001"))

    def test_level_intersections(self):
        w=[dict(file_start=11,file_stop=16),dict(file_start=19,file_stop=22)]
        for start,stop,value in ((8,11,0),(12,20,5),(18,19,0),(10,30,8),(20,21,1)):
            self.assertEqual(m.level_overlap(dict(level_start=start,level_stop=stop),w),value)

    def test_traces(self):
        path=RUNS/"0"
        ticks=m.read(path/"ticks1.csv")
        writes=m.read(path/"writes1.csv")
        other=[w for w in m.read(path/"other.csv") if 510<=w["tick"]<582]
        cost=m.io.read_cost(path/"prep.csv")[10]
        check=m.read(path/"preflight.csv")[0]

        def analyze():
            return m.analyze(ticks,writes,other,0,1,cost,check)

        rows,_,s,_=analyze()
        self.assertEqual(sum(t["completed_since_previous"] for t in rows),480)
        self.assertEqual(s["elapsed"],rows[11]["finish"]-rows[0]["begin"]+s["tail"])
        self.assertEqual(s["calls"],480*48)
        self.assertEqual(s["level_overlap"],sum(t["level_overlap"] for t in rows))
        self.assertTrue(0<=s["overlap_floor"]<=s["level_overlap"]<=s["compress"])
        for rec,key,bad in ((ticks[0],"calls",1919),(ticks[0],"reuse",0),(ticks[0],"section_alloc",ticks[0]["alloc"]+1),
                            (ticks[0],"level_start",0),(ticks[0],"level_stop",ticks[0]["level_stop"]-1),
                            (ticks[0],"blocks",1001),(ticks[-1],"biomes",1),(check,"blocks",0),(cost,"threads",1),
                            (writes[0],"done",ticks[-1]["finish"]+1),(writes[0],"x",0)):
            old=rec[key]
            rec[key]=bad
            with self.assertRaises(ValueError,msg=key):
                analyze()
            rec[key]=old

    def test_slot_release(self):
        writes=[dict(offer_begin=i,leave=100+i,zlib=i+1) for i in range(49)]
        writes.append(dict(offer_begin=101,leave=149,zlib=50))
        cost=dict(high=48,merged=0,invalid=0,oversized=0,rejected=0,full=1,packed=sum(range(1,49))+50)
        self.assertEqual(m.replay_slots(writes,cost),[writes[48]])
        for key in ("high","full","packed","merged"):
            with self.assertRaises(ValueError):
                m.replay_slots(writes,{**cost,key:cost[key]+1})

    def test_matched_bytes(self):
        # Validate that an otherwise plausible NBT digest change is rejected.
        with tempfile.TemporaryDirectory() as directory:
            tmp=Path(directory)
            for f in (0,1):
                (tmp/str(f)).mkdir()
                for p in (RUNS/str(f)).glob("writes*.csv"):
                    shutil.copyfile(p,tmp/str(f)/p.name)
            m.q.check_pair(tmp,1)
            path=tmp/"1/writes2.csv"
            digest=m.read(path)[0]["full"]
            other=("1" if digest[0]=="0" else "0")+digest[1:]
            path.write_text(path.read_text().replace(digest,other,1))
            with self.assertRaises(ValueError):
                m.q.check_pair(tmp,1)

    def test_pair_normalization(self):
        windows=[]
        for f in range(6):
            for p in range(4):
                n=m.mode(f,p)
                r=dict.fromkeys(m.METRICS,100-n)
                r["serialize"]=120-12*n
                r["alloc"]=1000-35*n
                windows.append(dict(fork=f,phase=p,reuse=n,**r))
        pairs,matched=m.compare(windows)
        ticks=[dict(**r,row=i,wall=r["mean"]+i) for r in windows for i in range(12)]
        m.count_ticks(ticks,pairs,matched)
        self.assertEqual((len(pairs),len(matched)),(12,12))
        for r in pairs+matched:
            self.assertEqual((r["wall_wins"],r["alloc_wins"],r["serialize_wins"]),(12,12,12))
            self.assertEqual((r["serialize"],r["mean"],r["alloc"]),(1,1,35))
        self.assertEqual({(r["phase"],r["raw_fork"]//2) for r in matched},
                         {(p,f) for p in range(4) for f in range(3)})
        pairs[0]["mean"]=121
        pairs[1]["mean"]=121
        forks,stats=m.summarize_pairs(pairs)
        self.assertEqual(len(forks),6)
        self.assertEqual((stats[0]["mean"],stats[0]["min_drop_one"],stats[0]["median"]),(21,1,1))
        with self.assertRaises(ValueError):
            m.compare(windows[1:]+windows[-1:])
        with self.assertRaises(ValueError):
            m.summarize_pairs(pairs[1:])


if __name__=="__main__":
    unittest.main()
