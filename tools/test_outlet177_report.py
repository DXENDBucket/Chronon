import gzip
from pathlib import Path
import tempfile
import unittest

import outlet177_report as r

BASE=r.d.EXP/"runs"


class Exchange(unittest.TestCase):
    def test_spend(self):
        for job,want in (("play",8),("cold",9)):
            cut=r.disk(BASE,job)
            self.assertEqual(cut["sent"],want)
            self.assertEqual(cut["unclaimed"]+want,cut["made"])

    def test_cancel_order_and_loss(self):
        log=(BASE/"play.txt").read_text().splitlines()
        r.events(log,"play")
        for suffix,other in ((",2,finish,2,3",",2,finish,2,4"),(",2,cancel,4,4",",2,finish,4,5"),
                             ("VERIFIED_RETURN","MISSING"),(",1,cancel,0,0",",1,finish,0,1")):
            changed=log.copy()
            i=next(i for i,line in enumerate(log) if line.endswith(suffix))
            changed[i]=log[i].replace(suffix,other)
            with self.assertRaises(ValueError): r.events(changed,"play")
        i=next(i for i,l in enumerate(log) if l.startswith("LIVE signal=") and l.endswith(",1"))
        log[i]="LIVE signal=99999,1"
        with self.assertRaisesRegex(ValueError,"comparator"): r.events(log,"play")

    def test_corrupt_image(self):
        with tempfile.TemporaryDirectory() as folder:
            for idx,err in ((7,"production mass"),(8,"withdrawals"),(9,"header")):
                raw=bytearray(gzip.decompress((BASE/"play.dat").read_bytes()))
                raw[raw.index(b"CH3\x01")+4*idx+3]^=1
                (Path(folder)/"play.dat").write_bytes(gzip.compress(raw))
                with self.assertRaisesRegex(ValueError,err): r.disk(Path(folder),"play")


if __name__=="__main__":
    unittest.main()
