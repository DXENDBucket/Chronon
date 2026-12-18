import unittest
from unittest.mock import patch
from collections import defaultdict

import mix175_report as r
from test_blast158_report import table


class Crossover(unittest.TestCase):
    def test_complements(self):
        d=r.d
        p,c=map(d.schedule,"PC")
        self.assertEqual(p.count("P"),12)
        self.assertTrue(all(x!=y for x,y in zip(p,c)))
        self.assertEqual(len(table(d.EXP,"refill")),46)
        self.assertEqual(len(table(d.EXP,"by_stack")),48)

    def test_return_and_replacement(self):
        j="0A175P"
        raw=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        for k,key,value in ((512,"offers",61440),(3*512,"drained",0),(512,"arm165",ord("P")),
                            (504,"logical165",0),(3*512,"scans",0),(4*512,"added",0)):
            with patch.dict(raw[k],{key:value}),self.assertRaises(ValueError):
                list(r.d.annotate(raw,r.d.JOBS[j]))

    def test_reject_duplicate_process(self):
        rows=[{"arm165":80}]*12160
        with self.assertRaisesRegex(ValueError,"alignment"):
            r.aligned(defaultdict(list),[rows,rows])


if __name__=="__main__":
    unittest.main()
