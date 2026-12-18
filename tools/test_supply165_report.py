import unittest
from unittest.mock import patch

import supply165_report as r


class Witness(unittest.TestCase):
    def test_callbacks(self):
        ref=r.read(r.old.d.EXP/"boundary/0A149P.dat")
        for j in r.d.JOBS:
            tag=r.read(r.d.EXP/f"boundary/{j}.dat")
            refill,obs=r.compare(tag,ref,j[-1])
            self.assertEqual(len(obs),48)
            self.assertEqual(len(refill),3 if j.endswith("C") else 6)
            with patch.dict(tag,{b"504_1_0_raw":tag[b"504_1_-1_raw"]}),self.assertRaisesRegex(ValueError,"callback"):
                r.compare(tag,ref,j[-1])
            if not j.endswith("C"):
                with patch.dict(tag,{b"supply_1_1":tag[b"supply_1_0"]}),self.assertRaisesRegex(ValueError,"contents"):
                    r.compare(tag,ref,j[-1])

    def test_damage(self):
        for j,c in r.d.JOBS.items():
            raw=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
            for k,key in ((504,"drained"),(504,"logical165"),(512,"offers"),(512,"raw"),
                          (512,"supply_marks"),(512,"order"),(520,"moved")):
                with patch.dict(raw[k],{key:raw[k][key]+1}),self.assertRaises(ValueError):
                    list(r.d.annotate(raw,c))


if __name__=="__main__":
    unittest.main()
