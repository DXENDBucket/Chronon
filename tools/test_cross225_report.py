import csv
from pathlib import Path
import tempfile
import unittest
import random
from coverage225 import Index

import cross225_report as r


class Cross(unittest.TestCase):
    def test_incremental(self):
        rng=random.Random(225)
        positions={}
        model=Index()
        def simulate(who,point):
            if point is None: positions.pop(who,None)
            else: positions[who]=point
            was=dict(model.masks)
            stats=model.move(who,point)
            expected={}
            totals={}
            for a,b in positions.values():
                for x in range(int(a//16)-9,int(a//16)+10):
                    for z in range(int(b//16)-9,int(b//16)+10):
                        dist=max(abs(x-a//16),abs(z-b//16))
                        circle=(x*16+8-a)**2+(z*16+8-b)**2<128**2
                        row=totals.setdefault((x,z),[0]*4)
                        for k,gate in enumerate((dist<=9,dist<=8,circle,dist<=6)):
                            row[k]+=gate
            for pos,(candidate,near,inside,tick) in totals.items():
                expected[pos]=1+2*bool(near)+4*bool(near and inside)+16*bool(near and inside and tick)
            self.assertEqual(model.counts,totals)
            self.assertEqual(model.masks,expected)
            self.assertEqual(stats["changed"],sum(was.get(k)!=expected.get(k) for k in was.keys()|expected.keys()))
            return stats
        simulate(0,(8,8))
        self.assertEqual(model.masks[(8,0)],3)
        simulate(1,(8,8))
        self.assertEqual(simulate(0,None)["changed"],0)
        for _ in range(72):
            simulate(rng.randrange(6),rng.choice([None,r.d.A,r.d.B,(rng.randrange(-800,800)/2,rng.randrange(-800,800)/2)]))
        for key in list(positions): simulate(key,None)
        self.assertFalse(model.counts)
        with self.assertRaisesRegex(ValueError,"half-grid"):
            model.move(0,(0.125,0))

    def test_plan(self):
        for name,n,local,shared,cells in [
            ("A",390,326,327,{(6,6)}),("B",405,327,331,{(7,0),(8,0),(7,1),(6,6)})]:
            j,s=r.MODELS[name]
            self.assertEqual(r.prev.counts(j),(644,534,n,0,shared))
            self.assertEqual(r.prev.counts(s),(644,534,n,0,local))
            self.assertEqual({(i%64-16,i//64-16) for i in range(2048) if j[i]!=s[i]},cells)
            self.assertTrue(all((a,b)==(23,7) for a,b in zip(j,s) if a!=b))

    def test_previous_position(self):
        a=r.MODELS["A"][0]
        cover=[dict(zip(r.prev.FIELDS,r.prev.counts(a)))]*768
        rows=list(r.compare("0VT",a*768,cover))
        self.assertEqual(rows[127]["shared"],0)
        self.assertEqual(rows[127]["separate"],1)
        self.assertGreater(rows[128]["shared"],0)
        self.assertEqual(rows[128]["other"],0)
        self.assertEqual(rows[128]["other_separate"],1)

    def test_position_record(self):
        pos="[208.5d, -60.0d, 99.5d]\n"*3
        r.positions(pos,[r.d.A])
        with self.assertRaisesRegex(ValueError,"actual player"):
            r.positions(pos,[r.d.B])

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            r.report(r.d.EXP,target)
            for f in target.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(r.d.EXP/f.name).read_bytes(),f.name)
            with (target/"windows.csv").open() as f:
                windows=list(csv.DictReader(f))
            self.assertEqual(len(windows),18)
            self.assertTrue(all(w["separate"]==w["neither"]==w["updates"]==w["builds"]=="0" for w in windows))
            self.assertEqual([int(w["other"]) for w in windows],[0]*13+[2,2,2,3,2])
            with (target/"moved.csv").open() as f:
                moved=list(csv.DictReader(f))
            self.assertEqual(len(moved),33)
            self.assertEqual({(int(v["x"]),int(v["z"])) for v in moved if v["simulation"]=="1"},
                             {(19,1),(19,11),(18,12),(19,12)})


if __name__=="__main__":
    unittest.main()
