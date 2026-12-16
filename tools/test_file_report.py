"""Accounting boundaries for the detailed file probe."""
from itertools import product
from pathlib import Path
import unittest

import file_report as m


def event(a,b,n=10,thread=3):
    return dict(begin=a,end=b,value=n,thread=thread)


class FileTimingTest(unittest.TestCase):
    def test_union_against_discrete_oracle(self):
        for a,b,c,d in product(range(-2,8),repeat=4):
            if a>b or c>d:
                continue
            slots=(set(range(a,b))|set(range(c,d))) & set(range(4))
            self.assertEqual(m.covered(0,4,[(c,d),(a,b),(a,b)]),len(slots))

    def test_anchor_intersection(self):
        # Above double precision. The shared interval has width one nanosecond.
        base=1_800_000_000_000_000_000
        clocks=[dict(start=base+13,value=10,hi=19),dict(start=base+30,value=21,hi=28)]
        self.assertEqual(m.calibrate(clocks),(base+2,base+3))
        clocks[0]["value"]=12
        with self.assertRaises(ValueError):
            m.calibrate(clocks)
        with self.assertRaises(ValueError):
            m.calibrate([dict(start=base,value=1,hi=50_000)])

    def test_stop_boundary(self):
        start=dict(event="jdk.SafepointBegin",begin=5,end=7,value=9)
        end=dict(event="jdk.SafepointEnd",begin=18,end=19,value=9)
        self.assertEqual(m.pauses([start,end],0,30),([(5,19)],[]))
        with self.assertRaises(ValueError):
            m.pauses([start],0,30)
        with self.assertRaises(ValueError):
            m.pauses([end],0,30)
        self.assertEqual(m.pauses([start],0,4),([],[]))
        self.assertEqual(m.pauses([end],25,30),([],[]))

    def test_region_identity(self):
        ws=[dict(file_start=1,file_stop=10,zlib=100)]
        data,header=event(1,5,105),event(7,10,8192)
        other,extra=event(2,6,106,4),event(7,8,8192,4)
        self.assertEqual(m.target_files(ws,[data,other,extra,header]),([(data,header)],[(other,extra)]))
        other["value"]=105
        for invalid in ([data,other,extra,header],[data],[data,event(7,8,1024)],[]):
            with self.assertRaises(ValueError):
                m.target_files(ws,invalid)
        with self.assertRaises(ValueError):
            m.target_files(ws*2,[data,header])

    def test_pauses_do_not_inflate_totals(self):
        t=dict(fork=0,pair=0,phase=0,path=3,row=2,tick=262,wall=90,cpu=16,serialize=20,
               metadata=50,compress=30,replace=5,level_cpu=0,level_overlap=2,gc_ms=0,pending=3,
               begin=0,finish=90,save_start=1,save_end=88,level_start=30,level_stop=60)
        s=dict(tick=262,metadata_start=20,metadata_stop=70,create_start=21,create_stop=24,
               open_start=32,open_stop=39,replace_start=61,replace_stop=66,thread=3)
        args=([(1,(31,41)),(2,(47,59))],[(40,55)],[(39,51)],[(40,49)])
        writes=[event(40,50),event(55,56,1600)]
        d=m.decompose(t,s,writes,*args)
        self.assertEqual((d["file_work"],d["remainder"],d["safe_outside"],d["unclassified"]),(26,24,2,22))
        self.assertEqual((d["io_overlap"],d["write_overlap"]),(28,11))
        for bad in (writes[1:],writes[::-1],[event(38,43),writes[1]],[event(40,50,10,8),writes[1]]):
            with self.assertRaises(ValueError):
                m.decompose(t,s,bad,*args)

    def test_host(self):
        root=Path(__file__).resolve().parents[1]/"experiments/26/runs"
        src=list(m.measure(root,0))
        rows,r=m.inspect(root,0,src)
        self.assertEqual((len(rows),r["target_writes"],r["level_writes"]),(48,3840,96))
        for d in rows:
            self.assertEqual(d["file_work"]+d["unclassified"]+d["safe_outside"],d["metadata"])
            self.assertGreaterEqual(d["remainder"],d["compress_rest"])
            self.assertLessEqual(d["write_overlap"],d["write1"]+d["write2"])
            self.assertLessEqual(d["io_overlap"],d["metadata"])

    def test_pair_direction(self):
        runs=[]
        for f,flag in enumerate(m.OBS):
            for p in range(4):
                _,r,threads=m.plan(f,p)
                value=(100+f//2+p+flag*7)
                w={k:value for k in ("mean","cpu","alloc","elapsed","tail","latency","crossings","growing",
                                    "over50","prep_full")}
                w.update({k:value*12 for k in ("serialize","metadata","compress","replace","serial","region")})
                runs.append(dict(w,fork=f,pair=f//2,trace=flag,phase=p,path=r+threads,zlib=100))
        for row in m.compare(runs):
            self.assertEqual((row["mean"],row["serial"]),(7,7))
        runs[0]["zlib"]+=1
        with self.assertRaises(ValueError):
            m.compare(runs)


if __name__=="__main__":
    unittest.main()
