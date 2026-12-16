import csv
from itertools import accumulate,permutations
from pathlib import Path
import unittest

import lanes_report as lanes


class Audit(unittest.TestCase):
    def test_balanced(self):
        lanes.balance(lanes.ORDERS)
        wrong=("0120","1201","2012")*2
        with self.assertRaises(ValueError):
            lanes.balance(wrong)
        # Every phase balanced, reversed sequence, but self-transitions.
        with self.assertRaises(ValueError):
            lanes.balance(("0000","1111","2222","2222","1111","0000"))

    def test_triplet(self):
        records=[dict(fork=i,pair=0,phase=0,path=i,tick=260,row=0,ordinal=7,x=210,z=211,
                      active=i,elapsed=13-i,shared=i,two=int(i==2),slot_full=0,gc_ms=0) for i in range(3)]
        for trial in permutations(records):
            self.assertEqual([r["delta"] for r in lanes.match(trial)],[1])
        for k,v in (("ordinal",5),("x",212),("phase",1),("fork",3),("active",3),("tick",261)):
            with self.assertRaises(ValueError):
                list(lanes.match([*records[:2],dict(records[2],**{k:v})]))
        for data in (records[:2],records+records):
            with self.assertRaises(ValueError):
                list(lanes.match(data))

    def test_fallback_and_late_release(self):
        writes=[dict(request=3,file_start=9,file_stop=11,offer_begin=4),
                dict(request=4,file_start=11,file_stop=13,offer_begin=6)]
        spans=[dict(queued=5,start=6,stop=9),dict(queued=0,start=0,stop=0)]
        self.assertEqual(lanes.replay(spans,writes,1),([8,10],[8,10],[10,12]))
        # A second job can actually finish earlier than the one-worker replay.
        spans[1]=dict(queued=7,start=7,stop=11)
        self.assertEqual(lanes.replay(spans,writes,2),([8,10],[8,12],[10,14]))
        with self.assertRaises(ValueError):
            lanes.replay(spans,writes,1)

    def test_handoff_and_fixed_budget_are_distinct(self):
        # Finish in 45 ms, but the next request arrives in 40 ms. The second
        # batch finishes exactly at the budget and has no following batch.
        win=dict(threads=0,elapsed=90_000_000,prep_queue=0,prep_encode=0,prep_used=0,
                 prep_cpu=0,mailbox_cpu=0,crossings=1)
        batches=[dict(first_request=a,last_done=b,prior=p,worker=0,offer=0,before=0,serialize=0)
                 for a,b,p in [(100,45_000_100,0),(40_000_100,90_000_100,1)]]
        spans=[dict.fromkeys(("thread","queued","start","stop","shared","two","cpu","alloc"),0)]*80
        writes=[dict(enter=0,done=b["last_done"]) for b in batches for _ in range(40)]
        lanes.service(spans,writes,[],batches,win)
        self.assertEqual((win["last_done_miss"],win["last_done_50"]),(1,0))
        self.assertIsNone(win["single_miss"])
        self.assertIsNone(batches[-1]["next_request"])
        batches[1]["prior"]=0
        with self.assertRaises(ValueError):
            lanes.service(spans,writes,[],batches,win)

    def test_archived_prefixes(self):
        # Independent expansion of the two maxima in the recurrence. Rebuild
        # every batch deadline from the full prefix, including earlier batches.
        root=Path(__file__).resolve().parents[1]/"experiments/30"
        with (root/"batches.csv").open(newline="") as f:
            batches=list(csv.DictReader(f))
        checked=0
        for fork in lanes.FORKS:
            folder=root/"runs"/str(fork)
            trace=lanes.read(folder/"spans.csv")
            for phase in range(4):
                rows=[b for b in batches if int(b["fork"])==fork and int(b["phase"])==phase]
                self.assertEqual(len(rows),12)
                ss=[s for s in trace if s["phase"]==phase]
                ws=lanes.read(folder/f"writes{phase}.csv")
                costs=list(accumulate((s["stop"]-s["start"] for s in ss),initial=0))
                files=list(accumulate((w["file_stop"]-w["file_start"] for w in ws),initial=0))
                for i,b in enumerate(rows):
                    pending=sum(w["done"]>ws[40*i]["request"] for w in ws[:40*i])
                    self.assertEqual(int(b["prior"]),pending)
                    self.assertEqual(int(b["last_done"]),max(w["done"] for w in ws[:40*(i+1)]))
                if not int(rows[0]["threads"]):
                    continue
                for key in ("single","enqueued","unlimited"):
                    release=[(s["queued"] or w["offer_begin"]) if key=="enqueued" else w["request"]
                             for s,w in zip(ss,ws,strict=True)]
                    ready=[max(release[k]+costs[i+1]-costs[k] for k in
                               ((i,) if key=="unlimited" else range(i+1))) for i in range(len(ws))]
                    for i,b in enumerate(rows):
                        n=40*(i+1)
                        self.assertEqual(int(b[key]),max(ready[k]+files[n]-files[k] for k in range(n)))
                        checked+=1
        self.assertEqual(checked,576)


if __name__=="__main__":
    unittest.main()
