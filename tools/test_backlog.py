"""Check the retained endpoint, explicit counterexamples and raw-accounting guards."""
import unittest
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
import circuit286_report as model
import lap285_report as lap
import empty287_report as run


class EmptyCircuit(unittest.TestCase):
    def test_order_change(self):
        tables=defaultdict(list)
        model.enumerate_orders(tables)
        trials=tables["ordered"]
        self.assertEqual((len(trials),sum(v["flip"] for v in trials)),(410,160))
        first=next(v for v in trials if v["flip"])
        self.assertEqual((first["budget"],first["cut"],first["size"]),(4,3,2))
        self.assertNotEqual(first["host"],first["candidate"])

    def test_wait_for_late_response(self):
        q=model.Circuit().run("dA rA +A wB dB")
        q.drain(8)
        self.assertEqual((q.cut,q.removed,q.polls),(0,0,8))
        q.run("sB1").drain(3)
        self.assertEqual(q.removed,1)
        self.assertEqual(q.order(),["B.1#2"])

    def test_keep_old_ticket(self):
        q=model.Circuit(trace=True).run("dA rA +A").drain(28)
        self.assertEqual((q.cut,q.head()),(2,"A.1#1"))
        q.run("-A dA").drain(20)
        slots=[v[2:4] for v in q.trace if v[1]=="slot"]
        self.assertEqual(slots,[["A.1#1","A.2#2"]])
        self.assertEqual(q.outstanding(),(0,0,0,0))

    def test_reentry_and_shutdown(self):
        t=defaultdict(list)
        model.special(t)
        by={v["name"]:v for v in t["boundary"]}
        for key in ("shutdown","unknown","fault","cancel","newDependency","replace"):
            self.assertFalse(by[key]["cut"])
        self.assertEqual(by["reentry"]["commits"],2)
        self.assertEqual(by["large"]["forced"],by["large"]["test"])
        self.assertEqual(t["outside"][0]["open_loop"],0)

    def test_admission_is_not_a_level_unload(self):
        fields=("initial checked held issued queued pending forced polls refused gen waiting removed expired "
                "saved unload marked width post_ready post_removed post_saved cut remaining staged open quota disabled")
        blank={k:0 for k in fields.split()}
        seq=[dict(blank,step=n,world=1,sites=15) for n in range(1,1537)]
        seq[4].update(checked=1,issued=1,queued=1,pending=1,removed=1,polls=1,quota=-1)
        cover=[dict(submitted=int(n==5),unloading=0) for n in range(1,769)]
        def calc(change):
            v=seq.copy()
            v[4]=v[4]|change
            with patch.object(lap.old.prev,"read",side_effect=[v,cover]):
                return lap.laps(defaultdict(list),"0BM",Path("."),detail=False)
        self.assertEqual(calc({})[5]["removed"],1)
        for delta in (dict(unload=1),dict(disabled=1),dict(staged=1),dict(cut=1),dict(quota=1),
                      dict(refused=1),dict(held=1),dict(initial=1),dict(sites=16),dict(remaining=1)):
            with self.subTest(delta=delta),self.assertRaises(ValueError):calc(delta)

    def test_pairs(self):
        self.assertEqual({j for p in run.PAIRS for j in p},set(run.d.JOBS))
        for a,b in run.PAIRS:
            self.assertEqual((run.d.active(a),run.d.active(b)),(False,True))
            self.assertEqual(run.d.detail(a),run.d.detail(b))
            self.assertEqual(run.d.layer(a),run.d.layer(b))


if __name__=="__main__":unittest.main()
