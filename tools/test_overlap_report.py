"""Pairing and cost reconciliation for the serialization experiment."""
import random
import unittest
from pathlib import Path

import overlap_report as m


def load(root):
    spans=[]
    for i in range(8):
        for ts,bs,w,bg,rows in m.measure(root,i):
            spans.extend(rows)
    return spans


class MatchingTest(unittest.TestCase):
    def test_opposite_window_order(self):
        def item(phase,arm,cost):
            f=(phase-1)^(arm==3)
            return dict(fork=f,pair=0,path=arm,phase=phase,row=1,tick=261+250*phase,
                        x=192,z=200,ordinal=8,begin=10,end=10+cost,elapsed=cost,active=0,shared=0,
                        idle=cost,cpu=0,alloc=0,prior=0,gc_ms=0,offer_active=0,prepare_active=0,
                        region_active=0,offer_ns=0,prepare_ns=0,region_ns=0)
        # Order by JVM, so independent filtering leaves the two phases reversed.
        data=[item(1,1,5),item(2,3,110),item(1,3,7),item(2,1,107)]
        for order in (data,list(reversed(data)),data[2:]+data[:2]):
            result=m.match(order)
            self.assertEqual([(r["phase"],r["delta_elapsed"]) for r in result],[(1,2),(2,3)])
        for field in ("x","z","tick","fork","phase","row","ordinal"):
            broken={**data[0],field:data[0][field]+1}
            with self.subTest(field=field),self.assertRaises(ValueError):
                m.match([broken,*data[1:]])
        for bad in (data[:3],data+data[:1]):
            with self.assertRaises(ValueError):
                m.match(bad)

    def test_worker_guards(self):
        window=dict(threads=2,prep_used=480,prep_encode=960,prep_queue=480)
        spans=[dict(phase=0,row=j//40,x=j,z=0,queued=10*j+1,start=10*j+2,stop=10*j+4,thread=1)
               for j in range(480)]
        writes=[dict(phase=0,row=j//40,x=j,z=0,slot_full=0,offer_begin=10*j,offer_end=10*j+2,
                     file_start=10*j+6) for j in range(480)]
        self.assertEqual(m.worker_timeline(spans,writes,window).query(1,6),(0,(3,2,0)))
        for field,value in (("x",1),("start",0),("stop",7),("queued",3),("thread",0)):
            with self.subTest(field=field),self.assertRaises(ValueError):
                m.worker_timeline([{**spans[0],field:value},*spans[1:]],writes,window)
        for field in ("prep_used","prep_queue","prep_encode"):
            with self.assertRaises(ValueError):
                m.worker_timeline(spans,writes,{**window,field:0})
        writes[0]["slot_full"]=1
        with self.assertRaises(ValueError):
            m.worker_timeline(spans,writes,window)

    def test_measurement(self):
        root=Path(__file__).resolve().parents[1]/"experiments/29/runs"
        spans=load(root)
        self.assertEqual(len(spans),7680)
        pairs=m.match(spans)
        random.Random(29).shuffle(spans)
        self.assertEqual(m.match(spans),pairs)
        self.assertEqual(len(list(m.repeat_changes(pairs))),1920)
        grouped=list(m.contributions(pairs))
        for j in range(-1,4):
            rows=[r for r in grouped if r["group"]==j]
            for dimension in ("active","exposure","either_gc","after_full","prior_nonempty","first"):
                sets=[g for g in rows if g["dimension"]==dimension]
                for field in ("samples","total"):
                    self.assertEqual(sum(g.get(field,0) for g in sets),rows[0][field])
        self.assertEqual(sum(r["delta_elapsed"] for r in pairs),
                         sum((r["path"]-2)*r["elapsed"] for r in spans))

    def test_independent_oracle(self):
        """Join by coordinate and NBT, then intersect each call with every job."""
        root=Path(__file__).resolve().parents[1]/"experiments/29/runs"
        samples={}
        for f in range(8):
            folder=root/str(f)
            rows=m.read(folder/"spans.csv")
            for phase in {r["phase"] for r in rows}:
                ss=[r for r in rows if r["phase"]==phase]
                jobs=[(r["start"],r["stop"]) for r in ss if r["thread"]]
                writes=m.read(folder/f"writes{phase}.csv")
                for r,w in zip(ss,writes,strict=True):
                    key=(f//2,phase,r["row"],r["x"],r["z"],w["full"],w["palettes"],w["zlib"])
                    a,b=r["begin"],r["end"]
                    clips=sorted((max(x,a),min(y,b)) for x,y in jobs if y>a and x<b)
                    merged,last=0,a
                    for x,y in clips:
                        merged+=max(0,y-max(last,x))
                        last=max(last,y)
                    double=sum(y-x for x,y in clips)-merged
                    active=sum(x<=a<y for x,y in jobs)
                    block=samples.setdefault(key,{})
                    self.assertNotIn(bool(jobs),block)
                    block[bool(jobs)]=(b-a,active,merged,double)
        by_coord={(r["pair"],r["phase"],r["row"],r["x"],r["z"]):r for r in m.match(load(root))}
        self.assertEqual(len(samples),3840)
        self.assertEqual(len(by_coord),len(samples))
        for key,block in samples.items():
            r=by_coord[key[:5]]
            a,b=block[False],block[True]
            self.assertEqual((b[0]-a[0],*b[1:]),(r["delta_elapsed"],r["active"],r["shared"],r["two"]))


if __name__=="__main__":
    unittest.main()
