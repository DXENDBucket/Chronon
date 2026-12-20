"""Adversarial checks for negative positions, bit order, storage and eligibility."""
import unittest
from packet268_report import classify
import bitmap261_report as bits
import empty263_runs as fast
import seam264_runs as seam
import cold265_runs as cold


class RegionTests(unittest.TestCase):
    def test_adjacent_regions(self):
        # Exhaust small windows crossing all four negative/positive boundaries.
        coords=(-33,-32,-31,-1,0,1,30,31,32)
        for x in coords:
            for z in coords:
                rx,rz=x//32,z//32
                mask=1<<((z%32)*32+x%32)
                for a,b in ((-1,0),(0,1),(0,0),(2,3),(3,-4),(32,1)):
                    for r in (0,1,3,31,32):
                        self.assertEqual(bits.clipped(mask,rx,rz,dict(x=x+a,z=z+b,r=r)),
                                         int(max(abs(a),abs(b))<=r))

    def test_cannot_certify_bad_output(self):
        good=dict(mode="E",skip=1,eligible=1,old=0,aborted=0,workerSuspect=0,reason="blank",seen=0)
        fast.validate("0EM",[good])
        for mutation in (dict(skip=0),dict(old=1),dict(workerSuspect=1),dict(aborted=1),
                         dict(reason="pending"),dict(seen=1),dict(eligible=0),dict(mode="S")):
            with self.assertRaises(ValueError):fast.validate("0EM",[good|mutation])
        with self.assertRaises(ValueError):fast.validate("0BM",[good])

    def test_exactly_one_difference_in_donor(self):
        a,b=[seam.nbt.compound(seam.nbt.decode(seam.record(k))) for k in (False,True)]
        self.assertEqual(b.pop(b"blending_data")[0],10)
        self.assertEqual(a,b)
        self.assertEqual(int.from_bytes(a[b"xPos"][1],"big"),511)
        self.assertEqual(int.from_bytes(a[b"zPos"][1],"big"),1)

    def test_packet_boundaries(self):
        pre=[("packet",0),("enabled",1),("reach",1)]
        post=[("handled",0)]
        self.assertEqual(classify(pre+[("awaiting",1)]+post),"awaiting")
        self.assertEqual(classify(pre+[("awaiting",0),("allowed",1),("placed",1)]+post),"use")
        with self.assertRaises(ValueError):classify(pre+[("awaiting",1),("allowed",1)]+post)
        with self.assertRaises(ValueError):classify(pre+[("awaiting",0)]+post)

    def test_no_forecast_ticket(self):
        scripts={cold.script(*v) for v in cold.SCHEDULE}
        self.assertEqual(len(scripts),1)
        self.assertFalse(any(line.split()[-1] in ("+","-") for line in scripts.pop().splitlines()))


if __name__=="__main__":unittest.main()
