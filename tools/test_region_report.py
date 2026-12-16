import csv
from pathlib import Path
from statistics import fmean
import tempfile
import unittest

import region_report as r


ROOT=r.run.EXP


def read(name):
    with (ROOT/name).open() as src:
        return list(csv.DictReader(src))


class RegionTests(unittest.TestCase):
    def test_new_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/"a"/"b"
            r.report(ROOT,dest)
            expected={p.name:p.read_bytes() for p in ROOT.iterdir() if p.suffix in {".html",".csv"}}
            self.assertEqual(len(expected),8)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in dest.iterdir()})

    def test_contracts(self):
        rows=read("runs/guards.csv")
        self.assertEqual(rows,read("repeat/guards.csv"))
        r.contracts(rows)
        for i,k,v in [(1,"calls","2"),(4,"published","false"),(8,"external","true"),
                      (13,"outcome","ok"),(21,"data","true"),(22,"published","true"),
                      (23,"blocked","false"),(23,"outcome","ok")]:
            bad=[x.copy() for x in rows]
            bad[i][k]=v
            with self.subTest(i=i,k=k):
                with self.assertRaises(ValueError):
                    r.contracts(bad)

    def test_split(self):
        row=dict(release=2,start=4,end=29,data_begin=5,data_end=15,head_begin=19,head_end=26)
        self.assertEqual(r.split(row,True),
                         dict(pre=1,data=10,between=4,head=7,post=3,outside=8,channels=17))
        with self.assertRaises(ValueError):
            r.split(row,False)
        for k,v in [("release",5),("data_begin",3),("head_begin",14),("end",25)]:
            with self.assertRaises(ValueError):
                r.split(dict(row,**{k:v}),True)

    def test_order(self):
        plans=[r.run.order(i) for i in range(6)]
        r.balance(plans)
        with self.assertRaises(ValueError):
            r.balance(plans[:-1]+plans[:1])
        with self.assertRaises(ValueError):
            r.balance([s[:12]+s[6:12] for s in plans])

    def test_deadlines_against_unaggregated_writes(self):
        table=read("batches.csv")
        self.assertEqual(len(table),1728)
        for (suite,f),rows in r.groups(table,("suite","fork")):
            folder=ROOT/suite/f
            windows={s["window"]:int(s["anchor"]) for s in read(folder/"windows.csv")}
            raw=dict(r.groups(read(folder/"region.csv"),("window",)))
            for item in rows:
                w=item["window"]
                j=int(item["tick"])
                due=windows[w]+50_000_000*j
                jobs=raw[w,]
                end=(j+1)*40
                last=max(int(x["end"]) for x in jobs[:end])
                self.assertEqual(last-due,int(item["response"]))
                self.assertEqual(sum(int(x["end"])>due+50_000_000 for x in jobs[:end]),int(item["unfinished"]))
                self.assertEqual(sum(int(x["end"])>due for x in jobs[:end-40]),int(item["prior"]))
                work=sum(int(x["end"])-int(x["start"]) for x in jobs[end-40:end])
                self.assertEqual(work,int(item["work"]))
                if int(item["arm"])>=3:
                    self.assertEqual(work,sum(int(item[k]) for k in r.STAGES[:5]))
                else:
                    self.assertEqual(item["post"],"")

    def test_paired_direction_and_leave_one_process_out(self):
        rows=read("batches.csv")
        effects=read("effects.csv")
        for a,b in r.PAIRS:
            for metric in (["work","post"] if a>=3 else ["work"]):
                def cost(group,i):
                    return fmean(int(x[metric]) for x in group if int(x["arm"])==i)
                d=[cost(g,b)-cost(g,a) for _,g in r.groups(rows,("suite","fork"))]
                self.assertEqual(len(d),12)
                e,=[x for x in effects if (int(x["a"]),int(x["b"]),x["metric"])==(a,b,metric)]
                self.assertAlmostEqual(fmean(d),float(e["mean"]),delta=.001)
                self.assertEqual(sum(x>0 for x in d),int(e["proc_higher"]))
                loo=[fmean(d[:i]+d[i+1:]) for i in range(12)]
                self.assertAlmostEqual(min(loo),float(e["omit_low"]),delta=.001)
                self.assertAlmostEqual(max(loo),float(e["omit_high"]),delta=.001)


if __name__=="__main__":
    unittest.main()
