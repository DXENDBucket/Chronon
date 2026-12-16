from bisect import bisect_right
import csv
from pathlib import Path
import random
import shutil
import tempfile
import unittest

import sync_report as m


def raw(folder,fork):
    with (m.run.EXP/folder/f"{fork}.csv").open(newline="") as f:
        return [{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]


class SyncReportTests(unittest.TestCase):
    def test_schedule(self):
        plans=[m.run.plan(f,p) for f in range(16) for p in range(2)]
        self.assertEqual(len(set(plans)),32)
        for order in plans:
            m.balance(order)
        # All positions are balanced but 0 -> 1 is too common.
        with self.assertRaisesRegex(ValueError,"transition"):
            m.balance("0123123023013012"*16)

    def test_raw_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"runs"
            shutil.copytree(m.run.EXP/"runs",path)
            with (path/"3.csv").open("ab") as f:
                f.write(b"\n")
            with self.assertRaisesRegex(ValueError,"raw files"):
                m.provenance(path,False)

    def test_shapes_and_clock(self):
        inputs={r["mode"]:r for r in raw("runs",0)}
        for mode,field in [(0,"second_bytes"),(1,"second_end"),(2,"flushes"),(3,"closes")]:
            r=inputs[mode]
            with self.subTest(field=field),self.assertRaises(ValueError):
                m.unpack({**r,field:r[field]+1},1644)
        r=inputs[2]
        for bad in [dict(opened=r["created"]-1),dict(second_start=r["first_end"]-1),
                    dict(close_ns=r["end"]-r["closing"]+1),dict(cleaned=r["end"]-1)]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                m.unpack({**r,**bad},1644)
        self.assertEqual(m.unpack(dict(r,due=r["begin"]),1644)["lag"],0)

    def test_pairing_and_summary(self):
        rows,_=m.load(m.run.EXP/"runs")
        pairs=list(m.pair(rows))
        random.Random(32).shuffle(rows)
        self.assertEqual(list(m.pair(rows)),pairs)
        with self.assertRaisesRegex(ValueError,"duplicate"):
            list(m.pair([*rows,rows[0]]))
        with self.assertRaisesRegex(ValueError,"quartet"):
            list(m.pair(rows[1:]))
        gzip=[r for r in pairs if r["cadence"] and r["base"]==2]
        self.assertEqual(len(gzip),512)
        self.assertEqual(sum(r["wall"]<0 for r in gzip),391)
        data=[[t["wall"] for t in rows if t["mode"]==k and t["cadence"]] for k in (2,3)]
        self.assertEqual(sum(r["wall"] for r in gzip),sum(data[1])-sum(data[0]))
        pooled=next(r for r in m.describe(rows) if r["fork"]==-1 and r["cadence"] and r["mode"]==3)
        self.assertEqual(pooled["wall_p99"],sorted(data[1])[506])
        self.assertIsNone(pooled["second_p99"])

    def test_releases_against_sorted_completions(self):
        for name in ("runs","cuts"):
            rows,phases=m.load(m.run.EXP/name,name=="cuts")
            self.assertEqual(sum(p["completed"] for p in phases),4096)
            self.assertTrue(all(p["last_unfinished"]==0 for p in phases if p["cadence"]))
            late=[]
            for f in range(8):
                schedule=[r for r in raw(name,f) if r["cadence"] and not r["warmup"]]
                ends=sorted(r["end"] for r in schedule)
                phase=[r for r in rows if r["fork"]==f and r["cadence"]]
                for i,(src,t) in enumerate(zip(schedule,phase,strict=True)):
                    due=src["due"]
                    self.assertEqual(t["prior"],i-bisect_right(ends,due))
                    self.assertEqual(t["unfinished"],i+1-bisect_right(ends,due+50_000_000))
                    self.assertEqual(bool(t["late"]),t["lag"]+t["wall"]>50_000_000)
                    if t["late"]:
                        late.append((f,i))
            self.assertEqual(late,[(2,133)] if name=="runs" else [(0,i) for i in range(185,190)])


if __name__=="__main__":
    unittest.main()
