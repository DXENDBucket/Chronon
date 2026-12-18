import unittest
from unittest.mock import patch

import series149_report as r


class Witnesses(unittest.TestCase):
    def test_slots(self):
        raw=(r.d.EXP/"boundary/0A149C.dat").read_bytes()
        tag=r.nbt.compound(r.gzip.decompress(raw))
        self.assertEqual(len(list(r.boundaries(tag))),48)
        for name,other in ((b"528_0_0_sink",b"528_1_0_sink"),(b"16_1_0_press",b"16_0_0_press"),
                           (b"512_1_-1_raw",b"512_1_0_raw"),(b"1032_0_-1_pipe",b"1032_0_1_pipe")):
            with self.subTest(name=name),patch.dict(tag,{name:tag[other]}),self.assertRaises(ValueError):
                list(r.boundaries(tag))

    def test_operation_counts(self):
        for job,c in r.d.JOBS.items():
            rows=r.d.batch.h.host.records(r.d.EXP/f"runs/{job}-ticks.csv.gz")
            rows=list(r.d.annotate(rows,c))
            r.verify(rows,c,job,16,True)
            for k,key in ((16,"moved"),(504,"direct"),(512,"cycled"),(528,"checks"),(1024,"restored")):
                with self.subTest(job=job,k=k,key=key),patch.dict(rows[k],{key:rows[k][key]+1}),self.assertRaises(ValueError):
                    r.verify(rows,c,job,16,True)


if __name__=="__main__":
    unittest.main()
