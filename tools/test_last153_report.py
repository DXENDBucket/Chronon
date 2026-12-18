import unittest
from unittest.mock import patch
import last153_report as r


class Last(unittest.TestCase):
    def test_edge(self):
        j="0A153C"
        c=r.d.JOBS[j]
        raw=r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz")
        rows=list(r.d.annotate(raw,c))
        self.assertEqual(r.check_work(rows,c,j,16,capture=True)["moved"],126*c[0])
        for k,field in ((496,"drained"),(504,"moved"),(504,"marks"),(504,"drained"),
                        (512,"scans"),(528,"views"),(1016,"turns"),(1024,"fast")):
            with self.subTest(k=k,field=field),patch.dict(raw[k],{field:raw[k][field]+1}),self.assertRaises(ValueError):
                list(r.d.annotate(raw,c))

    def test_early_clear(self):
        raw=(r.d.EXP/"boundary/0A153C.dat").read_bytes()
        tag=r.nbt.compound(r.gzip.decompress(raw))
        tag[b"504_1_0_raw"]=tag[b"504_1_-1_raw"]
        with self.assertRaisesRegex(ValueError,"504_1_0_raw"):
            list(r.previous.boundaries(tag))


if __name__=="__main__":
    unittest.main()
