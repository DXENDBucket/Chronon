"""Check accounting, rejection of ambiguous traces and control envelopes."""
from itertools import product
from pathlib import Path
import unittest

import stream_report as m
from backlog_audit import replay


def fixture():
    t={k:0 for k in m.FIELDS}
    t.update(tick=261,row=1,level_start=0,level_stop=80,compress=80,level_overlap=35)
    s=dict(tick=261,begin1=5,end1=20,begin2=40,end2=70,calls=3443455,
           bytes1=10,bytes2=29,header="1f8b08000000000000ff",sha256="a"*64)
    ws=[dict(file_start=1,file_stop=16,row=0),dict(file_start=35,file_stop=55,row=1)]
    return t,s,ws


class ProbeTest(unittest.TestCase):
    def test_oldest_age_can_fall_as_count_increases(self):
        # Four jobs per batch. After one long gap the producer arrives faster
        # than a FIFO server completing one job per time unit.
        jobs=[dict(row=r,request=0 if r==0 else 98+2*r,done=105+4*r+j)
              for r in range(12) for j in range(4)]
        result=replay(jobs,4)
        self.assertEqual((result["rises"],result["delta"],result["age_delta"]),(11,19,-88))
        self.assertEqual((result["growing"],result["count_only"]),(0,1))
        regular=[dict(row=r,request=4*r,done=4*r+j+1) for r in range(12) for j in range(4)]
        self.assertEqual(replay(regular,4)["count_growth"],0)
        self.assertEqual(replay(regular,4)["last_prior"],0)
        with self.assertRaises(ValueError):
            replay(jobs[:-1],4)

    def test_stages(self):
        t,s,ws=fixture()
        r=m.split(t,s,ws)
        self.assertEqual([r[k] for k in m.PARTS],[5,15,20,30,10])
        self.assertEqual((r["first_overlap"],r["second_overlap"],r["old_overlap"]),(11,15,11))
        self.assertEqual(r["residual"],35)

    def test_reject(self):
        t,s,ws=fixture()
        for key,bad in dict(tick=260,calls=334455,bytes1=11,bytes2=0,header="0"*20,sha256="0"*63,
                            begin1=-1,end1=41,begin2=71,end2=81).items():
            with self.subTest(key=key), self.assertRaises(ValueError):
                m.split(t,{**s,key:bad},ws)
        with self.assertRaises(ValueError):
            m.split(t,s,ws+ws)
        with self.assertRaises(ValueError):
            m.split(dict(t,compress=100),s,ws)

    def test_unseen_control_envelope(self):
        # Try every assignment of a missing first-write duration, in discrete milliseconds.
        # A lower limit of zero is feasible under the coarse timer alone.
        first=[2,1,5,3]
        base=[1,2,0,3]
        d=[dict(first=x*10**6,second=10**6,compress=(x+1)*10**6,base_compress=y*10**6)
           for x,y in zip(first,base)]
        possibilities=list(product(*(range(v+1) for v in base)))
        for r in m.thresholds(d,0):
            cut=r["cut_ms"]
            differences=[sum(v>=cut for v in first)-sum(v>=cut for v in ys) for ys in possibilities]
            self.assertEqual((r["delta_low"],r["delta_high"]),(min(differences),max(differences)))
            certain=min(sum(x>=cut>y for x,y in zip(first,ys)) for ys in possibilities)
            self.assertEqual(r["only_timed_certain"],certain)
        d[0]["first"]=20*10**6
        with self.assertRaises(ValueError):
            m.thresholds(d,0)

    def test_pairing(self):
        d=[dict(pair=p,tick=k,fork=2*p,path=k//12,phase=k//12,row=k%12) for p in range(4) for k in range(48)]
        plain=[dict(**{**r,"fork":r["fork"]+1},trace=0,wall=j,serialize=2,metadata=3,compress=1,
                    replace=1,gc_ms=0) for j,r in enumerate(d)]
        m.match(d,list(reversed(plain)))
        self.assertEqual([r["base_wall"] for r in d],list(range(192)))
        with self.assertRaises(ValueError):
            m.match(d,plain[:-1]+[plain[0]])
        plain[3]["path"]=2
        with self.assertRaises(ValueError):
            m.match(d,plain)

    def test_sensitivity(self):
        keys=("mean","serialize","metadata","compress","replace","cpu","alloc","elapsed","serial","tail","latency")
        rows=[dict(pair=j,path=k,**{key:x for key in keys})
              for k in range(-1,4) for j,x in enumerate([-1,1,3,33])]
        for r in m.sensitivity(rows):
            self.assertEqual((r["positive"],r["mean"],r["median"],r["min_without"],r["max_without"]),
                             (3,9,2,1,12.333))
        with self.assertRaises(ValueError):
            m.sensitivity(rows[1:])

    def test_recording(self):
        folder=Path(__file__).resolve().parents[1]/"experiments/27/runs"
        observed=m.observed(folder,0,list(m.shared.measure(folder,0)))
        self.assertEqual(len(observed),48)
        for d in observed:
            self.assertEqual(sum(d[k] for k in m.PARTS),d["compress"])
            self.assertLessEqual(d["old_overlap"],d["level_overlap"])


if __name__=="__main__":
    unittest.main()
