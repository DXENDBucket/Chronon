from collections import Counter
from pathlib import Path
import tempfile
import unittest

import cross61_report as v
from cross61_report import x


def balance(driver,arms,case):
    previous=Counter()
    for seq in driver.ROWS:
        previous.update(zip(seq,seq[1:]))
    case.assertEqual(previous,Counter((a,b) for a in arms for b in arms if a!=b))
    schedules=[driver.labels(j) for j in driver.JOBS]
    for schedule in schedules:
        case.assertEqual(len(schedule),24)
        for a in arms:
            case.assertEqual(sum(i for i,k in enumerate(schedule[8:]) if k==a),30)
    for row in zip(*schedules,strict=True):
        case.assertEqual(set(row),set(arms))


def rebuild(fn,root,count,case):
    with tempfile.TemporaryDirectory() as folder:
        out=Path(folder)
        fn(root,out)
        case.assertEqual(len(list(out.iterdir())),count)
        for f in out.iterdir():
            case.assertEqual(f.read_bytes(),(root/f.name).read_bytes())


class CrossTest(unittest.TestCase):
    def test_balance(self):
        balance(x,"PQBC",self)

    def test_witness(self):
        j=x.JOBS[0]
        rows=x.h.host.records(x.EXP/"runs"/(j+".csv.gz"))
        for k in ("label","mode","hits","skipped","order","made"):
            damaged=rows.copy()
            i=next(i for i,r in enumerate(rows) if r["mode"]==1 and r["made"])
            damaged[i]=dict(rows[i],**{k:rows[i][k]^1})
            with self.subTest(k=k),self.assertRaises(ValueError):
                x.validate(damaged,j)

    def test_placebo(self):
        rows=[dict(phase=p,contrast=k,mean_us=d) for p in ("all","progress","finish")
              for k,a in {"PQ":[-5,1,2,1],"BP":[6,6,6,2],"BC":[10,10,2,-1],"PC":[40,40,-1,-1]}.items()
              for d in a]
        self.assertEqual([t["signal"] for t in v.decisions(rows,v.CONTRASTS)],[0,0,1,0]*3)

    def test_rebuild(self):
        rebuild(v.report,x.EXP,7,self)


if __name__=="__main__":
    unittest.main()
