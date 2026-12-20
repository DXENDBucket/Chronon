from itertools import permutations
from pathlib import Path
import tempfile
import unittest

from unload235_report import (CASES,ROOT,Queue,ActiveQueue,backlog,budget,duplicate,enumerate_scripts,
                              interpose,phase_order,report,run,wall)


def case(name,mode="host"):
    return run(mode,CASES[name],True)


def snapshot(q):
    return (q.t,q.effects,dict(q.pending),list(q.queue),q.outstanding(),dict(q.people),q.stopped)


class Unload(unittest.TestCase):
    def test_replayed_order(self):
        self.assertEqual(case("arrive").order(),["A.1#1","C.1#2"])
        self.assertEqual(case("arrive","notify").order(),["C.1#2","A.1#1"])
        self.assertEqual(case("even").order(),["A.1#1","B.1#2"])
        self.assertEqual(case("odd").order(),["B.1#2","A.1#1"])
        self.assertEqual(case("odd","rank").order(),case("even").order())
        self.assertEqual(case("reentrant").order(),["B.1#2","A.1#1","C.1#3"])
        self.assertEqual(case("reentrant","notify").order(),["B.1#2","C.1#3","A.1#1"])

    def test_dependency_edges(self):
        self.assertFalse(case("one","saveEdge").removed)
        self.assertFalse(case("changedFuture","zero").removed)
        self.assertFalse(case("armRace","lostWake").removed)
        self.assertEqual(case("armRace","notify").removed,1)
        for name in ("newerPending","olderLate","refsFirst","futureFirst"):
            self.assertEqual(case(name).state(),case(name,"notify").state(),name)
            self.assertEqual(case(name).removed,1,name)
        self.assertEqual(case("reacquire").effects[0][0],2)
        self.assertEqual(case("reacquire","unsafeWake").effects[0][0],1)
        self.assertTrue(case("eight","unsafeWake").stopped)
        self.assertEqual(case("blockedBeforeDrop").seq,1)
        with self.assertRaises(ValueError): Queue().run("-A")
        with self.assertRaises(ValueError): Queue().run("wA sA1 sA1")

    def test_completion_and_removal(self):
        for name,state in (("cancel","cancel"),("fail","exception")):
            self.assertEqual(case(name+"BeforePoll").removed,1)
            after=case(name+"AfterPoll")
            self.assertEqual(after.removed,0)
            self.assertEqual(after.effects,[(1,"completion","A.1#1",state)])
        self.assertEqual(case("failWhileParked").removed,1)
        self.assertEqual(case("failWhileParked","notify").removed,0)
        self.assertFalse(case("back").removed)
        self.assertEqual(case("sameIdentity").order(),["A.2#3","B.1#2"])
        self.assertEqual(case("sameIdentity","generation").order(),["B.1#2","A.2#3"])
        self.assertEqual(case("newIdentity").order(),["a.1#2"])
        self.assertFalse(case("newIdentity","merge").removed)
        self.assertEqual(case("otherDimension","merge").removed,2)
        self.assertEqual([x[1] for x in case("noContent").effects],
                         ["remove","remove","saveCall","remove","saveCall","levelUnload"])

    def test_virtual_budget(self):
        data=list(budget())
        first={r["mode"]:r for r in data if r["frame"]==1}
        self.assertEqual(first["host"]["checks"],16)
        self.assertEqual(first["reuse"]["checks"],64)
        self.assertFalse(first["host"]["save_budget"])
        self.assertTrue(first["notify"]["save_budget"])
        self.assertEqual({r["removed"] for r in data if r["frame"]==4},{1})
        order={r["mode"]:r["order"] for r in wall()}
        self.assertNotEqual(order["host"],order["reuse"])
        self.assertEqual(order["host"],order["closed"])

    def test_no_external_change_needed(self):
        rows=list(backlog())
        self.assertTrue(all(r["drops"]<=200 and not r["allowed"] for r in rows))
        self.assertTrue(all(r["minimum"]==0 for r in rows if r["frame"]<10))
        second={r["mode"]:r for r in rows if r["frame"]==11}
        self.assertEqual(second["host"]["first"],"B.1#2")
        self.assertEqual(second["prefix"]["first"],"B.1#2")
        self.assertEqual(second["notify"]["minimum"],0)
        self.assertEqual(second["notify"]["removed"],0)
        self.assertEqual(second["cancelOld"]["removed"],0)

    def test_only_active_holders(self):
        for script in ("dA +A","dA rA +A dA","dA rA da","dA p1 +A"):
            with self.assertRaises(ValueError): ActiveQueue().run(script)
        with self.assertRaises(ValueError): ActiveQueue().phase("A"*201,0)
        self.assertEqual(phase_order("host",n=2).order(),["A.2#3","B.2#4"])
        self.assertEqual(phase_order("host",n=3).order(),["B.2#4","A.2#3"])
        for mode in ("notify","rank","generation","cancelOld"):
            self.assertEqual(phase_order(mode,n=3).order(),["A.2#3","B.2#4"])
        self.assertEqual(interpose("host").order(),["A.2#3","B.1#2"])
        for mode in ("notify","generation","cancelOld"):
            self.assertEqual(interpose(mode).order(),["B.1#2","A.2#3"])
        self.assertEqual(duplicate("host").order(),["A.3#4","B.2#5"])
        self.assertEqual(duplicate("merge").order(),["B.2#5","A.3#4"])

    def test_restricted_phase_enumeration(self):
        for first in ("AB","BA"):
            for release in ("AB","BA"):
                for last in ("AB","BA"):
                    for n in range(1,9):
                        args=first,n,release,last
                        ref=phase_order("host",*args)
                        expected=first[::-1] if n%2 else first
                        self.assertEqual("".join(x[0] for x in ref.order()),expected)
                        self.assertFalse(ref.active or ref.pending or ref.queue)
                        for mode in ("prefix","closed"):
                            self.assertEqual(snapshot(phase_order(mode,*args)),snapshot(ref))

    def test_no_lost_poll(self):
        scripts=enumerate_scripts()
        self.assertEqual(len(scripts),123)
        for sample in [*CASES.values(),*((s,{},{}) for s in scripts)]:
            ref=run("host",sample)
            for mode in ("reuse","closed","prefix"):
                q=run(mode,sample)
                self.assertEqual(snapshot(ref),snapshot(q),(mode,sample))
                self.assertEqual(ref.polls,q.polls+q.elided)
                self.assertEqual(ref.failures,q.failures+q.elided)

    def test_all_three_holder_orders(self):
        # Vary release order and re-acquisition at a precisely controlled boundary.
        for k in range(1,11):
            for order in permutations("ABC"):
                for hold in order:
                    script=(f"dA dB dC +A +B +C p{k} "+" ".join("-"+h for h in order)+
                            f" +{hold} p2 -{hold} p8")
                    self.assertEqual(snapshot(Queue().run(script)),snapshot(Queue("prefix").run(script)))

    def test_outputs(self):
        root=ROOT/"experiments/235"
        with tempfile.TemporaryDirectory() as folder:
            output=Path(folder)
            report(root,output)
            self.assertEqual({p.name for p in output.iterdir()},
                             {p.name for p in root.iterdir() if p.suffix in (".json",".csv")})
            for p in output.iterdir(): self.assertEqual(p.read_bytes(),(root/p.name).read_bytes(),p.name)


if __name__=="__main__":
    unittest.main()
