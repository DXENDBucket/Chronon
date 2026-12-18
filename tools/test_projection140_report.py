from itertools import product
from pathlib import Path
import tempfile
import unittest

import projection140 as model
import projection140_report as report
import projection140_runs as runs

EXP=runs.ROOT/"experiments/140"


class Projection(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            report.report(EXP,out)
            for name in ("cuts.csv","summary.csv","probes.csv"):
                self.assertEqual((EXP/name).read_bytes(),(out/name).read_bytes())

    def test_two_slots_all_paths(self):
        values=((0,0),(1,1),(1,2),(2,1))
        pairs=tuple(product(values,repeat=2))
        for before,middle,after in product(pairs,repeat=3):
            page=model.Page.load(runs.ITEMS,before)
            peer=model.Replica(1)
            peer.accept(page.snapshot(True))
            for state in (middle,after):
                for i,(key,q) in enumerate(state):
                    page.put(i,key,q)
                self.assertEqual(tuple(page.get(i) for i in range(2)),state)
            peer.accept(page.seal())
            self.assertEqual((peer.slots,peer.cut),(after,1))

    def test_controlled_access(self):
        page=model.Page.load(runs.ITEMS,[(1,64),(2,64),(0,0)])
        initial=page.snapshot()
        for src,dst,q in ((0,1,1),(0,0,1),(0,2,65),(0,2,1.5),(-1,1,1)):
            with self.assertRaises(ValueError):
                page.move(src,dst,q,64)
            self.assertEqual(page.snapshot(),initial)
        page.move(0,2,1,64)
        with self.assertRaisesRegex(ValueError,"seal"):
            page.snapshot()
        page.seal()
        page.cut=2**32-1
        with self.assertRaisesRegex(ValueError,"epoch"):
            page.seal()

    def test_reject_without_partial_install(self):
        page=model.Page.load(runs.ITEMS,[(1,64),(2,64),(0,0)])
        peer=model.Replica(1)
        peer.accept(page.snapshot())
        previous=peer.slots
        # Valid CRC on every malformed input. The first list entry is itself valid.
        for codec,k,body,reason in (
            (model.LIST,2,b"\0\0\x02\0\0\0\x01\0","index"),
            (model.LIST,1,b"\0\0\x03\0","slot value"),
            (model.MASK,1,b"\x80\x02\0","mask"),
            (model.DENSE,1,b"\x02\0\x01\0\0\0","change count"),
            (model.DENSE,1,b"\x02\0\x01\0","short"),
            (model.EMPTY,0,b"\0","trailing")):
            with self.assertRaisesRegex(ValueError,reason):
                peer.accept(model.frame(codec,1,1,3,2,k,0,body))
            self.assertEqual((peer.slots,peer.cut),(previous,0))
        page.put(0,1,63)
        peer.accept(page.seal())
        self.assertEqual(peer.slots[0],(1,63))

    def test_gap_recovery_and_schema(self):
        page=model.Page.load(runs.ITEMS,[(1,64),(2,64),(0,0)])
        peer=model.Replica(1)
        peer.accept(page.snapshot())
        page.move(0,2,1,64)
        page.seal()
        page.move(0,2,1,64)
        skipped=page.seal()
        with self.assertRaisesRegex(ValueError,"gap"):
            peer.accept(skipped)
        peer.accept(page.snapshot(True))
        self.assertEqual(peer.slots,((1,62),(2,64),(1,2)))
        other=model.Page.load(runs.ITEMS[::-1],peer.slots)
        other.cut=3
        with self.assertRaisesRegex(ValueError,"schema"):
            peer.accept(other.snapshot())
        with self.assertRaisesRegex(ValueError,"epoch"):
            peer.restore(1)
        with self.assertRaisesRegex(ValueError,"dictionary"):
            model.Page(3,runs.ITEMS*2)

    def test_limits(self):
        self.assertEqual([model.layout(256,k,2)[1] for k in (0,16,17,240,241)],
                         [model.EMPTY,model.LIST,model.MASK,model.MASK,model.DENSE])
        rows,_=report.replay(list(runs.cases()))
        last={r["case"]:r for r in rows}
        self.assertEqual([last[k+"-128"]["delta_bytes"] for k in ("count","mixed","relocate")],
                         [535,631,1047])
        for k in (47,48):
            row=last[f"occupancy-{k}-1"]
            self.assertEqual(row["full_bytes"]<row["inline_bytes"],k==48)
            self.assertLess(row["indexed_bytes"],row["inline_bytes"])
        self.assertGreater(last["occupancy-128-128"]["indexed_bytes"],
                           last["occupancy-128-128"]["inline_bytes"])

    def test_mutated_liquid_observation(self):
        rows=runs.fluid_rows()
        rows[1]["event"]=rows[2]["event"]
        with self.assertRaisesRegex(ValueError,"oracle fluid"):
            report.replay(rows)


if __name__=="__main__":
    unittest.main()
