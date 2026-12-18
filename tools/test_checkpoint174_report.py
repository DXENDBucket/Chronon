import unittest
from unittest.mock import patch

import checkpoint174_report as r
from test_blast158_report import table


class Writes(unittest.TestCase):
    def test_matched(self):
        self.assertEqual(len(table(r.d.EXP,"paired")),8)
        for t in table(r.d.EXP,"totals"):
            if t["scope"]=="tail":
                self.assertEqual(int(t["encodes"]),int(t["job"][:2]))
                self.assertEqual(int(t["made"]),int(t["job"][:2])*64*76*2)

    def test_overlap(self):
        req=dict(enter=1,file=10,written=14,exit=15)
        self.assertEqual(r.coverage([req],5,10)["prep_pct"],50)
        with self.assertRaisesRegex(ValueError,"concurrent"):
            r.coverage([req,req],5,10)

    def test_real_callbacks(self):
        d=r.d.Trial(56)
        j=next(iter(d.JOBS))
        root=r.d.EXP/"56"
        req=r.read(root/f"requests/{j}.csv.gz")
        enc=r.read(root/f"runs/{j}-encode.csv.gz")
        raw=r.d.prev.prior.batch.h.host.records(root/f"runs/{j}-ticks.csv.gz")
        rows=list(d.annotate(raw,d.JOBS[j]))
        r.validate(rows,req,enc,56)
        for item,key,value in ((req[-1],"done",0),(req[-1],"file",0),(rows[-1],"fence_begin",0),
                               (rows[-2],"forced",0),(req[-1],"kind",1),(req[-1],"x",-1)):
            with patch.dict(item,{key:value}),self.assertRaises(ValueError):
                r.validate(rows,req,enc,56)


if __name__=="__main__":
    unittest.main()
