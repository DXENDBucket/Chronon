"""Offline checks for the IOWorker experiment."""
from pathlib import Path
import unittest

import mailbox_report as m


class MailboxTest(unittest.TestCase):
    def test_plan(self):
        for f in range(4):
            self.assertCountEqual([m.plan(f,p) for p in range(6)],[(s,i) for s in (32,40,-24) for i in range(2)])

    def test_slot_accounting(self):
        p=dict(enabled=1,used=10,offered=16,high=8,merged=0,full=2,oversized=1,invalid=2,rejected=1,packed=123)
        m.validate_slots(p,16,234)
        for key,bad in (("enabled",0),("used",9),("high",49),("merged",1),("packed",235),("full",-1)):
            with self.assertRaises(ValueError):
                m.validate_slots({**p,key:bad},16,234)

    def test_recorded(self):
        path=Path(__file__).resolve().parents[1]/"experiments/22/runs"
        samples=list(m.measure(path,0))
        self.assertEqual(len(samples),6)
        for ticks,batches,w,_ in samples:
            self.assertEqual(sum(t["completed_since_previous"] for t in ticks),w["writes"])
            self.assertEqual(ticks[-1]["pending"],0)
            self.assertEqual(w["elapsed"],ticks[11]["finish"]-ticks[0]["begin"]+w["tail"])
            self.assertEqual(max(b["last_done"] for b in batches),batches[-1]["last_done"])
            self.assertEqual(sum(b["width"] for b in batches),w["writes"])
        d=path/"0"
        ticks=m.read(d/"ticks1.csv")
        writes=m.read(d/"writes1.csv")
        bg=[r for r in m.read(d/"other.csv") if 510<=r["tick"]<582]
        prep=m.read_cost(d/"prep.csv")[3]
        for rec,key,bad in ((ticks[0],"left",1),(ticks[0],"blocked",1),(writes[0],"done",ticks[-1]["finish"]+1),
                            (writes[0],"zlib",0),(prep,"enabled",0),(prep,"used",0),(writes[0],"x",1000),
                            (writes[0],"file_stop",writes[0]["leave"]+1)):
            old=rec[key]
            rec[key]=bad
            with self.assertRaises(ValueError):
                m.analyze(ticks,writes,bg,0,1,prep)
            rec[key]=old

    def test_pairs(self):
        table=[dict(fork=f,size=n,phase=p,enabled=on,**{k:12-on for k in
                    ("mean","p95","p99","elapsed","tail","latency","peak","crossings","serialize",
                     "metadata","zlib","gap","cpu","alloc")})
               for f in range(4) for p in range(6) for n,on in (m.plan(f,p),)]
        pairs=m.compare(table)
        self.assertEqual(len(pairs),12)
        self.assertTrue(all(r["elapsed"]==1 and r["tail"]==1 for r in pairs))
        pairs[0]["elapsed"]=101
        first=m.sensitivity(pairs)[0]
        self.assertEqual((first["median"],first["mean"],first["min_drop_one"]),(1,26,1))


if __name__=="__main__":
    unittest.main()
