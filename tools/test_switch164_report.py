import unittest
from unittest.mock import patch

import switch164_report as r
import blast158_report as verify
from test_blast158_report import table

d=r.d


class Cross(unittest.TestCase):
    def test_boundaries(self):
        for j in d.JOBS:
            lead=j.endswith("C")
            for k in (0,120,121,280,601,760,12280,12296):
                self.assertEqual(d.route(j,k),lead)
            for k in (281,440,441,600):
                self.assertNotEqual(d.route(j,k),lead)
        for i in range(19):
            for j in d.JOBS:
                window=range(121+640*i,121+640*(i+1))
                self.assertEqual(sum(d.route(j,k) for k in window),320)

    def test_complement(self):
        runs=[]
        for j,c in d.JOBS.items():
            rows=list(d.annotate(d.batch.h.host.records(d.EXP/f"runs/{j}-ticks.csv.gz"),c))
            runs.append(rows[121:12281])
            verify.audit(rows,c,j,d.CHUNKS,d.route)
            t=rows[281]
            with patch.dict(t,wire=1-t["wire"]),self.assertRaisesRegex(ValueError,"backend"):
                verify.audit(rows,c,j,d.CHUNKS,d.route)
        r.split(*runs)
        for key in ("wire","order","made","added"):
            t=runs[0][300]
            with patch.dict(t,{key:t[key]^1}),self.assertRaisesRegex(ValueError,"complement"):
                r.split(*runs)

    def test_coverage(self):
        cells=table(d.EXP,"final")
        self.assertEqual(len(cells),32)
        for job in d.JOBS:
            self.assertEqual(sum(int(t["product"]) for t in cells if t["job"]==job),94371840)
        periods=table(d.EXP,"periods")
        self.assertEqual(len(periods),19*3*2)
        for t in periods:
            self.assertEqual(int(t["ticks"]),640 if t["job"]=="both" else 320)
        for t in table(d.EXP,"route"):
            if t["job"]=="both":
                self.assertEqual(int(t["ticks"]),12160)
                self.assertEqual(int(t["made"]),1520*61440)


if __name__=="__main__":
    unittest.main()
