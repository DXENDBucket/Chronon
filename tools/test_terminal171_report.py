import unittest
from unittest.mock import patch

import terminal171_report as r
from test_blast158_report import table


class Performance(unittest.TestCase):
    def test_exit(self):
        self.assertEqual(len(table(r.d.EXP,"terminal")),54)
        for row in table(r.d.EXP,"totals"):
            self.assertEqual(int(row["commits"]),544768)
            self.assertEqual(int(row["physical"]),0 if row["job"][-1]=="C" else 272384*18)

    def test_fence(self):
        j="0A171C"
        raw=r.d.prior.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        for k,v in ((-2,{"fence_ns":1}),(-1,{"fence_ns":0}),(-1,{"target_done":0}),(-1,{"failed":1})):
            with patch.dict(raw[k],v),self.assertRaises(ValueError):
                list(r.d.annotate(raw,r.d.JOBS[j]))

    def test_backend(self):
        for job in ("0A171P","0A171C"):
            c=r.d.JOBS[job]
            rows=list(r.d.annotate(r.d.prior.batch.h.host.records(r.d.EXP/f"runs/{job}-ticks.csv.gz"),c))
            for k in ("restored","tail170","checks","meter","payload"):
                with patch.dict(rows[-1],{k:-1}),self.assertRaises(ValueError):
                    r.audit(rows,c,job,56,r.d.route)


if __name__=="__main__":
    unittest.main()
