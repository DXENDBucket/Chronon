import unittest
from unittest.mock import patch
import stream152_report as r


class CheckInput(unittest.TestCase):
    def test_charge_admission_and_drain(self):
        j="0A152C"
        c=r.d.JOBS[j]
        rows=list(r.d.annotate(r.d.batch.h.host.records(r.d.EXP/f"runs/{j}-ticks.csv.gz"),c))
        access=r.audit(j,c,rows)
        self.assertEqual((access["scans"],access["drained"]),(2,2048))
        for k,key in ((16,"scans"),(504,"drained"),(528,"synced")):
            with self.subTest(step=k),patch.dict(rows[k],{key:0}),self.assertRaises(ValueError):
                r.audit(j,c,rows)

    def test_saved_slot_change(self):
        tag=r.nbt.compound(r.gzip.decompress((r.d.EXP/"boundary/0A152C.dat").read_bytes()))
        self.assertEqual(len(list(r.boundaries(tag))),48)
        for k in (b"16_0_0_raw",b"16_0_0_pipe",b"16_0_0_press"):
            with self.subTest(key=k),patch.dict(tag,{k:tag[k.replace(b"_0_0_",b"_0_-1_")]}),self.assertRaises(ValueError):
                list(r.boundaries(tag))


if __name__=="__main__":
    unittest.main()
