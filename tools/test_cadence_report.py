from collections import Counter
import csv
from pathlib import Path
import tempfile
import unittest

import cadence_report as c

ROOT=c.host.EXP


class CadenceTests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"tables"
            c.report(ROOT,out)
            expected={p.name:p.read_bytes() for p in ROOT.iterdir() if p.suffix in {".csv",".html"}}
            self.assertEqual(len(expected),7)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in out.iterdir()})

    def test_rotation(self):
        for f in range(0,6,2):
            self.assertEqual(list(c.inputs(f)),list(c.inputs(f+1)))
            counts=Counter(i for t,i,v in c.inputs(f))
            self.assertEqual(Counter(counts.values()),{12:60,2:360})
        for t in c.STARTS:
            self.assertEqual({i//140 for f in range(0,6,2) for k,i,v in c.inputs(f) if k==t},{0,1,2})

    def test_pending_overwrite(self):
        first=dict(slot=1,queued=1,group=1,entered=0,begin=0,end=0,left=0,size=0,done=10)
        second=dict(slot=1,queued=2,group=1,entered=3,begin=4,end=6,left=8,size=100,done=9)
        c.check_pending([first,second])
        for wrong in (dict(slot=2),dict(done=3),dict(size=7),dict(group=2),dict(queued=5)):
            with self.assertRaises(ValueError):
                c.check_pending([{**first,**wrong},second])

    def test_reject_wrong_request_and_late_flush(self):
        clock,edits,_,_=c.load(ROOT/"runs",0)
        for bad in ("version","done"):
            writes=c.read(ROOT/"runs/0/writes.csv")
            w=writes[-1]
            w[bad]+=1 if bad=="version" else clock[w["tick"]]["saved"]
            with self.assertRaises(ValueError):
                c.check_writes(0,clock,edits,writes)

    def test_reject_stale_disk(self):
        for f in (0,1):
            clock,_,by_slot,_=c.load(ROOT/"runs",f)
            disk=c.read(ROOT/f"runs/{f}/disk.csv")
            if f==0:
                disk[0]["version"]=0
            else:
                disk[-1]["version"]=1
            with self.assertRaises(ValueError):
                c.check_disk(f,clock,by_slot,disk)

    def test_accounting(self):
        for f in (0,3,4):
            data=c.load(ROOT/"runs",f)
            flow,visible,views=c.analyze(f,*data)
            self.assertEqual(len(views),420)
            self.assertEqual(sum(r["edits"] for r in flow),1440)
            for r in flow:
                self.assertEqual(r["files"]+r["merged"],r["requests"])
                self.assertEqual(r["active_requests"]-r["active_repeat"],r["slots"])
            for r in visible:
                if r["tick"] in (494,744,791,800):
                    self.assertEqual(r["unchanged"]+r["stale"],0)

    def test_no_edit_flushes(self):
        with (ROOT/"paths/quiet.csv").open() as stream:
            events=list(csv.DictReader(stream))
        calls=[e for e in events if e["event"]=="chronon.Barrier" and int(e["tick"])>=80]
        self.assertEqual(len(calls),24)
        for r in calls:
            self.assertEqual(int(r["dirty"]),0)
            start=int(r["start"])
            writes=[e for e in events if e["event"]=="jdk.FileWrite" and e["target"]=="fixture" and
                    start<=int(e["start"])<start+int(r["duration"])]
            self.assertEqual(Counter(e["store"] for e in writes),{"entities":40})
            sizes=[int(e["bytes"]) for e in writes]
            self.assertEqual((sizes.count(8192),sum(sizes)),(20,178231))
