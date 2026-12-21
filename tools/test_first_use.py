"""Counterexamples for visit ownership, actual transport order and sender accounting."""
from collections import defaultdict
from pathlib import Path
import unittest

import first307_report as current
from use306_report import frames,expected,rows

EXP=Path(__file__).resolve().parents[1]/"experiments"


class VisitIdentity(unittest.TestCase):
    def test_original_repeated_terrain(self):
        data=rows(EXP/"306/replay.csv")
        diffs=[(r["job"],r["visit"],r["legacy"],r["one"]) for r in data if r["one"]!=r["legacy"]]
        self.assertCountEqual(diffs,[("4BM","23","4","0"),("repeat","3","4","0"),("repeat","11","0","4")])

    def test_no_click_after_return(self):
        frame=dict(visit=2,accepted=1,x=32,location=64)
        known=set()
        self.assertEqual(expected(frame,known),0)
        self.assertEqual(expected(frame|{"x":64},known),3)
        self.assertEqual(expected(frame|{"x":64},known),0)

    def test_rejected_then_valid(self):
        frame=dict(visit=9,accepted=0,x=32,location=32)
        seen=set()
        self.assertEqual(expected(frame,seen),0)
        self.assertEqual(expected(frame|{"accepted":1},seen),4)
        self.assertEqual(expected(frame|{"accepted":1,"visit":17},seen),0)

    def test_lost_frame(self):
        events=[dict(event="applied",x=32)]*248+[dict(event="send",x=32,ns=1,step=2)]
        with self.assertRaisesRegex(ValueError,"cardinality"):list(frames(events,[]))
        with self.assertRaisesRegex(ValueError,"order"):list(frames(events,[dict(x=64,z=0)]))

    def test_numbered_client_order(self):
        line,=[r for r in rows(EXP/"306/race.csv") if r["job"]=="3BM" and r["x"]=="64"]
        self.assertEqual((line["client"],line["needed"],line["gap"]),("6","7","322000"))
        self.assertEqual(int(line["confirm"])-int(line["handled"]),13600)
        self.assertTrue(int(line["available"])<int(line["fall"])<int(line["send"])<int(line["correction"]))


class Service(unittest.TestCase):
    def setUp(self):
        self.p=dict(event="posted",a=14,b=1,c=0,x=2,step=130,ns=32)
        self.q=self.p|dict(event="runPacket",ns=47)
        self.events=[dict(event=name,ns=t,x=32,b=2,a=0,c=1,step=146) for t,name in
                     enumerate(("extra","take","send","finish"),100)]

    def test_handler_identity(self):
        t=defaultdict(list)
        current.flight(t,"0BM",[self.p,self.q])
        self.assertEqual(t["flight"][0]["wait"],15)
        for invalid in [self.q|dict(ns=29),self.q|dict(b=2),self.q|dict(x=3),self.q|dict(a=3)]:
            with self.assertRaises(ValueError):current.flight(defaultdict(list),"0BM",[self.p,invalid])

    def test_lost_or_duplicate_handler(self):
        for events in ([self.p],[self.p,self.q,self.q]):
            with self.assertRaises(ValueError):current.flight(defaultdict(list),"0BM",events)

    def test_extra(self):
        t=defaultdict(list)
        current.handoffs(t,"1BM",self.events)
        self.assertEqual(t["single"][0]["elapsed"],3)

    def test_wrong_neighbour(self):
        for change in (dict(x=33),dict(a=1),dict(b=1),dict(c=0)):
            events=self.events.copy()
            events[1]=events[1]|change
            with self.assertRaisesRegex(ValueError,"centre"):current.handoffs(defaultdict(list),"1BM",events)

    def test_wrong_count(self):
        for events in [self.events[:2]+self.events[1:],self.events[:-1],self.events[0:2]+self.events[3:]]:
            with self.assertRaises(ValueError):current.handoffs(defaultdict(list),"1BM",events)

    def test_feedback_order(self):
        from feedback307 import pending,BAND
        epochs=[-BAND-1,-BAND,0,BAND,BAND+1,BAND+2,BAND+3]
        sent=[dict(sent=i,epoch=t) for i,t in enumerate(epochs)]
        self.assertEqual(pending(sent,5,0),(1,4))
        self.assertEqual(pending(sent,0,0),(0,0))

    def test_wrong_position(self):
        events=[self.p|dict(x=3),self.q|dict(x=3),dict(event="vertical",step=131,a=1,x=32)]
        with self.assertRaisesRegex(ValueError,"motion cause"):current.handoffs(defaultdict(list),"1BM",events)


if __name__=="__main__":unittest.main()
