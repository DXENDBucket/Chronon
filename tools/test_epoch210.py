"""Self-contained protocol tests plus the #203 archive and #210 process evidence."""
import random
import tempfile
import unittest

import epoch210 as e
import epoch210_runs as d
import epoch210_report as r
from epoch210_owner import Owner


class TestProtocol(unittest.TestCase):
    sid=d.stream("unit")

    def seed(self,db,*pages):
        plan=e.prepare(db,self.sid,len(pages),None,enumerate(pages))
        self.assertEqual(e.commit(db,plan),"committed")
        return plan.after

    def test_randomized_shapes(self):
        rng=random.Random(210)
        for n in (1,2,15,16,17,53,255,256,257,4097):
            db=e.Memory()
            full=[rng.randbytes(i%13) for i in range(n)]
            head=self.seed(db,*full)
            for _ in range(15):
                indices=rng.sample(range(n),rng.randint(0,min(n,9)))
                writes=[(i,rng.randbytes(rng.randrange(48))) for i in indices]
                plan=e.prepare(db,self.sid,n,head,writes)
                for i,v in writes: full[i]=v
                self.assertEqual(e.commit(db,plan),"committed")
                self.assertEqual(e.commit(db,plan),"already")
                head,actual=e.recover(db,self.sid,plan.after)
                self.assertEqual(actual,tuple(full))

    def test_immutable_cut_aba_unknown_access(self):
        src=bytearray(b"paid")
        host=Owner([src,b"stock"])
        a=host.freeze()
        src[:]=b"changed"
        host.replace(0,b"spent")
        host.replace(0,b"paid")
        b=host.freeze()
        self.assertEqual(a.pages[0].value,b"paid")
        self.assertEqual(a.pages[0].value,b.pages[0].value)
        with self.assertRaisesRegex(e.Refused,"wrong owner version"): b.pin(a.pages)
        self.assertEqual(b.dirty,(0,))
        host.unknown_access()
        with self.assertRaisesRegex(e.Refused,"untracked"): host.freeze()

    def test_out_of_order_and_foreign_capture(self):
        db=e.Memory()
        owner=Owner([b"old"])
        first=owner.freeze()
        confirmed=first.plan(db,self.sid,None,None)
        e.commit(db,confirmed)
        owner.replace(0,b"paid")
        middle=owner.freeze()
        owner.replace(0,b"spent")
        last=owner.freeze()
        with self.assertRaisesRegex(e.Refused,"missing owner history"):
            last.plan(db,self.sid,confirmed.after,first)
        with self.assertRaisesRegex(e.Refused,"missing owner history"):
            middle.plan(db,self.sid,confirmed.after,Owner([b"old"]).freeze())
        self.assertEqual(e.recover(db,self.sid)[1],(b"old",))

    def test_reject_duplicate_or_missing_key(self):
        db=e.Memory()
        for writes in ([(0,b"a")],[(0,b"b"),(0,b"b")],[(0,b"x"),(2,b"y")]):
            with self.assertRaises(e.Refused): e.prepare(db,self.sid,2,None,writes)
        self.assertTrue(db.empty())
        head=self.seed(db,b"paid",b"stock")
        with self.assertRaises(e.Refused): e.prepare(db,self.sid,1,head,[])
        with self.assertRaises(e.Refused): e.recover(db,d.stream("another"))
        db.witness=None
        with self.assertRaises(e.Refused): e.recover(db,self.sid)
        with self.assertRaises(e.Refused): e.prepare(db,self.sid,1,None,[(0,b"restart")])
        stale=e.prepare(e.Memory(),self.sid,1,None,[(0,b"restart")])
        with self.assertRaisesRegex(e.Refused,"orphaned store"): e.commit(db,stale)

    def test_visible_without_parent_history_but_not_without_inherited_page(self):
        db=e.Memory()
        first=self.seed(db,b"barrel",b"route")
        plan=e.prepare(db,self.sid,2,first,[(0,b"player")])
        e.commit(db,plan)
        del db.objects[first.root]
        self.assertEqual(e.recover(db,self.sid,plan.after)[1],(b"player",b"route"))
        del db.objects[e.digest(b"Proute")]
        with self.assertRaises(e.Refused): e.recover(db,self.sid)
        with self.assertRaises(e.Refused): e.commit(db,plan)

    def test_torn_witness_no_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=e.Directory(tmp)
            self.seed(db,b"barrel")
            (db.authority/"receipt").write_bytes(db.token()[:-1])
            with self.assertRaises(e.Refused): e.recover(e.Directory(tmp),self.sid)


class TestEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tables=r.analyze(d.ROOT/"experiments/210")

    def test_process_matrix(self):
        rows=self.tables["process"]
        self.assertEqual(sum(r["processes"] for r in rows),66)
        self.assertEqual(sum(r["old"] for r in rows),50)
        self.assertEqual(sum(r["lost_reply"] for r in rows),8)

    def test_count_balance_is_not_identity(self):
        for mode in d.MODES:
            rows=[r for r in self.tables["capture"] if r["mode"]==mode and r["mixed"]]
            self.assertEqual(len(rows),60)
            self.assertEqual(sum(x["balanced"] for x in rows),9)
            self.assertEqual(sum(x["byte_equal"] for x in rows),2)
            self.assertEqual(sum(x["pre_pin_bad_but_balanced"] for x in rows),7)
            self.assertEqual(sum(x["owner_refused"] for x in rows),58)

    def test_unreported_write_is_not_magic(self):
        for mode in d.MODES:
            rows={x["coverage"]:x for x in self.tables["ownership"] if x["mode"]==mode}
            self.assertEqual(rows["declared_unknown"]["new_commit"],0)
            self.assertEqual(rows["missed_container"]["surplus"],1)
            self.assertEqual(rows["missed_both"]["surplus"],0)
            self.assertEqual(rows["missed_both"]["outcome"],"wrong")

    def test_byte_cost_boundaries(self):
        a,b=self.tables["scale"][-2:]
        self.assertLess(a["staged_index_B"],b["staged_index_B"])
        self.assertEqual(a["verification_reads_B"],b["verification_reads_B"])
        self.assertGreater(a["verification_reads_B"],a["flat_index_B"])


if __name__=="__main__":
    unittest.main()
