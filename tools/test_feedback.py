"""Adversarial offline joins and interval classification for Beyond Feedback."""
import unittest
from collections import defaultdict
from pathlib import Path
import batch310
import progress310_report as p
import marker311_report as m
from beyond_dispatch import rows


def event(name,t,x=32,lane=8,ack=0):
    return dict(event=name,ns=t,epoch=t,step=600,x=x,b=lane,c=ack<<16)


class Receipts(unittest.TestCase):
    def setUp(self):
        self.events=[event("regular",1),event("send",2,lane=1),event("finish",3,ack=1),
                     event("extra",4,ack=1),event("send",5,lane=1),event("finish",6,ack=2),
                     event("feedback",7,ack=1),event("feedback",8)]
        self.frames=[dict(sent=2,epoch=20),dict(sent=5,epoch=21)]

    def replay(self):
        t=defaultdict(list)
        batch310.audit(t,310,"0BM",self.events,self.frames)
        return t["batch"]

    def test_two_inflight(self):
        self.events=[e|{"step":650} for e in self.events]
        self.assertEqual([(r["receipt"],r["extra"]) for r in self.replay()],[(7,0),(8,1)])

    def test_missing_feedback(self):
        self.events.pop()
        with self.assertRaisesRegex(ValueError,"drain"):self.replay()

    def test_missed_packet(self):
        del self.events[1]
        with self.assertRaisesRegex(ValueError,"batch"):self.replay()

    def test_wrong_batch_delta(self):
        self.events[6]["c"]=0
        with self.assertRaisesRegex(ValueError,"sequence"):self.replay()

    def test_order(self):
        self.frames.reverse()
        with self.assertRaisesRegex(ValueError,"batch"):self.replay()

    def test_clear_is_conservative(self):
        d=p.evaluate("g","all",[dict(low=a,high=b,raw=c) for a,b,c in
                     [(0,1,3),(1,2,0),(2,2,1),(2,3,0),(0,0,1),(0,0,2)]],"raw")
        self.assertEqual((d["busy"],d["miss"],d["silent"],d["below"]),(2,2,1,3))
        self.assertEqual((d["clear"],d["false"],d["stale"]),(2,1,2))

    def test_old_backlog_is_not_all_extra(self):
        lines=rows(309,"prior")
        for j,step,expected in [("9BM",768,("27","0")),("5BM",470,("2","11"))]:
            r,=[e for e in lines if e["job"]==j and e["step"]==str(step) and e["extra"]=="0"]
            self.assertEqual((r["regular"],r["resumed"]),expected)


class Challenge(unittest.TestCase):
    def setUp(self):
        self.job="0BM"
        self.events=[event("send",1),event("markSent",2,1),event("markCost",3,1),
                     event("markReply",4,1),event("combined",5,8),event("regular",6)]
        for e in self.events:e.update(a=0,b=0,step=650)
        self.events[1]["a"]=8
        self.events[4]["a"]=1
        self.events[-1]["b"]=8
        self.log=[dict(event="marked",serial=1,value=1,visit=1)]
        self.row=dict(job=self.job,step=650,raw=1,low=0,high=0,valid=1,best=1)

    def audit(self):
        t=defaultdict(list,progress=[self.row])
        with p.patch.object(m.v,"parse",return_value=self.log):
            m.marker(t,self.job,Path("."),self.events)
        return t

    def test_in_order(self):
        self.assertEqual(self.audit()["pairedSignal"][0]["marker"],0)

    def test_observation_before_replace(self):
        self.log[0]["serial"]=0
        with self.assertRaisesRegex(ValueError,"crossed prefix"):self.audit()

    def test_lost_reply(self):
        del self.events[3]
        with self.assertRaisesRegex(ValueError,"missing response"):self.audit()

    def test_duplicate_reply(self):
        self.events.insert(4,self.events[3])
        with self.assertRaisesRegex(ValueError,"missing response"):self.audit()

    def test_wrong_token(self):
        self.events[3]["x"]=2
        with self.assertRaisesRegex(ValueError,"crossed prefix"):self.audit()

    def test_impossible_advance(self):
        self.row.update(low=1,high=1)
        with self.assertRaisesRegex(ValueError,"overclaim"):self.audit()


if __name__=="__main__":unittest.main()
