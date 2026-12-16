"""Checks for experiment 28. Exercise the design independently of the host."""
from itertools import product
from pathlib import Path
import unittest

import crossover_report as m


class CrossoverTest(unittest.TestCase):
    def test_design_and_independent_flips(self):
        masks=m.run.MASKS
        m.check_design(masks)
        for j in range(16):
            bits=list(m.run.BITS)
            bits[j]=str(1-int(bits[j]))
            other=[m.run.schedule(i,bits) for i in range(8)]
            m.check_design(other)
            diff={(i,k) for i,(a,b) in enumerate(zip(masks,other)) for k in range(48) if a[k]!=b[k]}
            self.assertEqual(diff,{(2*(j//4)+i,12*(j%4)+k) for i in (0,1) for k in range(12)})
        with self.assertRaises(ValueError):
            m.check_design([masks[0]]*8)
        with self.assertRaises(ValueError):
            m.check_design(["01"*24,"10"*24]*4)

    def test_captures(self):
        mask=m.run.MASKS[0]
        rows=[dict(tick=260+250*(j//12)+j%12,timed=int(x),sha256="b"*64,bytes=103) for j,x in enumerate(mask)]
        stamps=[dict(tick=s["tick"],bytes1=10,bytes2=93,sha256=s["sha256"]) for s in rows if s["timed"]]
        self.assertEqual(len(m.validate_log(mask,rows,stamps)),24)
        for records in (stamps[:-1],stamps[::-1],[dict(stamps[0],bytes2=94),*stamps[1:]],
                        [dict(stamps[0],sha256="c"*64),*stamps[1:]]):
            with self.assertRaises(ValueError):
                m.validate_log(mask,rows,records)
        with self.assertRaises(ValueError):
            m.validate_log(m.run.MASKS[1],rows,stamps)

    def test_block_totals(self):
        # All 16 blocks have the same net count effect, but 192 correlated positions.
        rows=[dict(pair=i,phase=p,path=int(m.shared.ORDERS[i][p]),row=r,compress=10**7,
                   base_compress=10**7-(r==0),wall=50*10**6,base_wall=50*10**6+(r==1),
                   metadata=0,base_metadata=0) for i,p,r in product(range(4),range(4),range(12))]
        blocks=list(m.block_scores(rows))
        results={r["metric"]:r for r in m.tests(blocks)}
        self.assertEqual(results["compress10"]["difference"],16)
        self.assertEqual(results["compress10"]["extreme"],2)
        self.assertEqual(results["over50"]["difference"],-16)
        self.assertEqual(results["metadata"]["p"],1)
        self.assertEqual(results["wall"]["difference"],-0.083)
        with self.assertRaises(ValueError):
            list(m.block_scores(rows[1:]))

    def test_recording(self):
        folder=Path(__file__).resolve().parents[1]/"experiments/28/runs"
        ts,ds=[],[]
        for i in range(8):
            for t,b,w,_,d in m.measure(folder,i):
                self.assertEqual(w["trace"],-1)
                self.assertTrue(all(x["trace"]==-1 for x in t[12:]))
                self.assertEqual([x["trace"] for x in b],[x["trace"] for x in t[:12]])
                self.assertEqual(t[0]["previous"],-1)
                ts.extend(t)
                ds.extend(d)
        m.pair(ds,ts)
        self.assertEqual(len(ds),192)
        table=list(m.arms(ts))
        self.assertEqual([r["samples"] for r in table if r["group"]=="previous"],[16,16,88,88,88,88])
        for t in ts:
            if t["row"]>0:
                self.assertIn(t["previous"],(0,1))
        ds[1]["previous"]=1-ds[1]["previous"]
        with self.assertRaises(ValueError):
            m.pair(ds,ts)


if __name__=="__main__":
    unittest.main()
