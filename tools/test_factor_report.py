"""Factorial balance, original-input matching and paired effects."""
from pathlib import Path
import shutil
import tempfile
import unittest

import factor_report as m

RUNS=Path(__file__).resolve().parents[1]/"experiments/25/runs"


def synthetic():
    windows,ticks=[],[]
    for f,order in enumerate(m.ORDERS):
        for p,s in enumerate(order):
            state=int(s)
            # Reuse alone saves 5, precompression alone saves 8 and together
            # they save 17, leaving an additional 4. A phase effect cancels in aggregate.
            cost=(40,35,32,23)[state]+p+f
            values={k:cost*(m.COUNT if k in m.TOTALS else 1) for k in m.METRICS}
            windows.append(dict(fork=f,layout=f%2,phase=p,path=state,**values))
            for i in range(m.COUNT):
                ticks.append(dict(fork=f,phase=p,row=i,wall=cost,alloc=cost,serialize=cost))
    return windows,ticks


class FactorsTest(unittest.TestCase):
    def test_balance(self):
        m.balance(m.ORDERS)
        for f in range(8):
            self.assertCountEqual([m.plan(f,p) for p in range(4)],[(f%2,r,t) for r in (0,1) for t in (0,2)])
        with self.assertRaises(ValueError):
            m.balance(("0123","0123","1230","1230","2301","2301","3012","3012"))
        with self.assertRaises(ValueError):
            m.balance((m.ORDERS[2],)+m.ORDERS[1:])

    def test_effects(self):
        w,t=synthetic()
        diff=m.compare(w,t)
        self.assertEqual(len(diff),96)
        expected={"0-1":5,"2-3":9,"0-2":8,"1-3":12,"0-3":17,"interaction":4}
        for e in m.effects(diff):
            self.assertEqual(e["mean"],expected[e["contrast"]])
            self.assertEqual(e["min_drop_fork"] is None,e["group"]=="matched")
        for d in diff:
            if d["group"]=="fork":
                self.assertEqual({d[f"fork_{s}"] for s in range(4)},{d["index"]})
            else:
                self.assertEqual({d[f"phase_{s}"] for s in range(4)},{d["index"]%4})
                self.assertEqual({d[f"fork_{s}"]%2 for s in range(4)},{d["index"]//4})
            if d["contrast"]=="0-3":
                self.assertEqual(d["wall_wins"],12)
        with self.assertRaises(ValueError):
            m.effects(diff[:-1])

    def test_missing_or_relabelled(self):
        w,t=synthetic()
        with self.assertRaises(ValueError):
            m.compare(w[1:]+w[-1:],t)
        with self.assertRaises(ValueError):
            m.compare(w,t[1:])
        w[0]["path"]=3
        with self.assertRaises(ValueError):
            m.compare(w,t)

    def test_slot_flags(self):
        writes=[dict(x=i,slot_full=int(i==2),offer_begin=2*i,offer_end=2*i+1,enter=12+2*i,leave=14+2*i)
                for i in range(5)]
        m.check_mailbox(writes,[writes[2]])
        with self.assertRaises(ValueError):
            m.check_mailbox(writes,[writes[1]])
        writes[-1]["offer_end"]=13
        with self.assertRaises(ValueError):
            m.check_mailbox(writes,[writes[2]])
        writes[-1]["offer_end"]=9
        writes[2]["slot_full"]=2
        with self.assertRaises(ValueError):
            m.check_mailbox(writes,[writes[2]])

    def test_overlap_origin(self):
        t=dict(row=3,level_start=10,level_stop=30,level_overlap=16)
        rows=[dict(row=j,file_start=a,file_stop=b,x=j,z=200,zlib=901)
              for j,(a,b) in enumerate([(0,10),(10,13),(15,19),(21,39),(40,50)])]
        result=m.overlaps(t,rows)
        self.assertEqual((result["older_overlap"],result["current_overlap"],result["overlaps"]),(7,9,3))
        self.assertEqual((result["largest_row"],result["largest_overlap"],result["region_time"]),(3,9,18))
        self.assertEqual(m.overlaps(dict(t,level_overlap=0),[])["largest_overlap"],0)
        with self.assertRaises(ValueError):
            m.overlaps(dict(t,row=2),rows)
        with self.assertRaises(ValueError):
            m.overlaps(t,rows[2:])

    def test_measured(self):
        samples=list(m.measure(RUNS,0))
        self.assertEqual(len(samples),4)
        for ticks,batches,w,_,skipped in samples:
            self.assertEqual(w["prep_full"],len(skipped))
            self.assertEqual(w["prep_used"]+len(skipped),480 if w["threads"] else 0)
            self.assertEqual(w["serial"],sum(b["worker"]+b["offer"] for b in batches))
            self.assertEqual(sum(t["completed_since_previous"] for t in ticks),480)
            self.assertTrue(all(t["path"]==w["path"] for t in ticks))
            self.assertEqual(ticks[-1]["pending"],0)

    def test_input_check(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp=Path(directory)
            for f in (0,2):
                path=tmp/str(f)
                path.mkdir()
                for p in (RUNS/"0").glob("writes*.csv"):
                    shutil.copyfile(p,path/p.name)
            m.q.check_input(tmp,2)
            p=tmp/"2/writes0.csv"
            digest=m.read(p)[0]["full"]
            changed=("a" if digest[0]!="a" else "b")+digest[1:]
            p.write_text(p.read_text().replace(digest,changed,1))
            with self.assertRaisesRegex(ValueError,"write 0"):
                m.q.check_input(tmp,2)


if __name__=="__main__":
    unittest.main()
