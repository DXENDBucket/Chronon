"""Counterexamples to inferring lost time and eligibility from a queue total or a holder alone."""
import unittest
from collections import defaultdict
from holder322 import link,cohorts
from fork321_report import summarize

class ProducerTest(unittest.TestCase):
    def setUp(self):
        self.p=dict(work=9,x=32,z=0,start_ns=100,sort_ns=70,executor_ns=15,bridge_ns=3,
                    conversion_ns=2,span_ns=100,wrapped=7,called=7)
        self.w=dict(task=12,seq=3,source=8,x=32,z=0,start_ns=120,until_continuation_ns=75,
                    span_ns=95,returned=5,resumed=8)

    def joined(self):
        t=defaultdict(list)
        link(t,"j",self.w,{8:[self.p]})
        v,=t["fullwait"]
        self.assertEqual(v["span"],sum(v[k] for k in ("queue","executor","body","other","resume")))
        return v

    def test_overlap_only(self):
        row=self.joined()
        self.assertEqual((row["compatible"],row["queue"],row["executor"],row["body"]),(1,50,15,5))

    def test_completion_before_body(self):
        self.w["until_continuation_ns"]=25
        row=self.joined()
        self.assertEqual((row["compatible"],row["queue"],row["other"]),(0,0,25))

    def test_completion_after_wrapper(self):
        self.w["until_continuation_ns"]=81
        self.assertEqual(self.joined()["compatible"],0)

    def test_wrong_position(self):
        self.p["z"]=1
        with self.assertRaises(ValueError):self.joined()

    def test_wrong_identity(self):
        self.w["source"]=7
        with self.assertRaises(KeyError):self.joined()

    def test_ambiguous_producer(self):
        with self.assertRaises(ValueError):link(defaultdict(list),"j",self.w,{8:[self.p,self.p]})

    def test_negative_resume(self):
        self.w["span_ns"]=74
        with self.assertRaises(ValueError):self.joined()

class EpisodeTest(unittest.TestCase):
    def test_tick_769_is_not_an_idle_gap(self):
        t=defaultdict(list)
        records=[dict(job="j",tick=k,frame=i+2,station=0,next=-1,scan=0,gate=0,issued=0,
            duration=3,to_command=-1,no_poll=0,queued=1,polls=n,staged=0,revived=0,
            expired=0,refused=n,open=1,unload=0) for i,(k,n) in enumerate(
            [(767,0),(768,2),(769,0),(769,3),(770,1),(771,0)])]
        summarize(t,"j",records)
        e,=t["episodes"]
        self.assertEqual((e["ticks"],e["failed"],e["tail"]),(3,6,2))

    def test_unaccounted_reactivation(self):
        with self.assertRaises(ValueError):
            cohorts(defaultdict(list),"j",[dict(revived=1)])

if __name__=="__main__":unittest.main()
