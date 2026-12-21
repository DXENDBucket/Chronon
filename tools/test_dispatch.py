"""Negative checks against the real protocol, without starting any game process."""
from collections import defaultdict
from pathlib import Path
import unittest

import dispatch295_report as ledger
from edits299_report import verify_frames
from visit255_report import parse

ROOT=Path(__file__).resolve().parents[1]/"experiments"


class ReplacementChecks(unittest.TestCase):
    def setUp(self):
        self.accepted=[dict(epoch=10),dict(epoch=109)]
        self.samples=[dict(source=0,epoch=100,delay=100000000),
                      dict(source=1,epoch=101,version=1),
                      dict(source=2,epoch=102,version=2),
                      dict(source=1,epoch=110,version=2)]
        verify_frames(self.accepted,self.samples)

    def test_missing_delta(self):
        self.samples[2]["source"]=1
        with self.assertRaisesRegex(ValueError,"lost update"):verify_frames(self.accepted,self.samples)

    def test_revisit_reverts(self):
        self.samples[-1]["version"]=1
        with self.assertRaisesRegex(ValueError,"stale return"):verify_frames(self.accepted,self.samples)

    def test_late_correction(self):
        self.samples[2]["epoch"]=111
        with self.assertRaisesRegex(ValueError,"order"):verify_frames(self.accepted,self.samples)


class SenderChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.events=parse(ROOT/"296/runs/1BM-visit.csv.gz")

    def replay(self,events):
        tables=defaultdict(list)
        ledger.queues(tables,"1BM",events,True)
        return [r for r in tables["pass"] if r["extra"]]

    def mutation(self,pick,field,change):
        events=list(self.events)
        index=pick(events)
        row=events[index].copy()
        row[field]=change(row[field])
        events[index]=row
        with self.assertRaises(ValueError):self.replay(events)

    def test_empty_does_not_spend_credit(self):
        slots=self.replay(self.events)
        self.assertEqual((len(slots),sum(not e["sent"] for e in slots)),(43,32))
        for e in slots:
            if not e["sent"]:self.assertEqual(e["credit"],e["remainder"])

    def test_refill_on_continuation(self):
        self.mutation(lambda events:next(i for i,e in enumerate(events) if e["event"]=="extra")+1,"a",lambda x:x+1000)

    def test_wrong_player_on_take(self):
        self.mutation(lambda events:next(i for i,e in enumerate(events) if e["event"]=="take"),"b",lambda x:3-x)

    def test_wrong_cancel(self):
        self.mutation(lambda events:next(i for i,e in enumerate(events) if e["event"]=="forget" and e["c"]),"c",lambda _:0)

    def test_phantom_capacity(self):
        self.mutation(lambda events:next(i for i,e in enumerate(events) if e["event"]=="chance" and e["c"]%100==4),
                      "c",lambda x:x-4)

    def test_ack_without_batch(self):
        self.mutation(lambda events:next(i for i,e in enumerate(events) if e["event"]=="feedback"),"c",lambda x:x+65536)


if __name__=="__main__":unittest.main()
