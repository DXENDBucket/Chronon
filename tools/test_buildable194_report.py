import gzip
from pathlib import Path
import tempfile
import unittest
import buildable194_report as r

BASE=r.d.EXP/"runs"


class Buildable(unittest.TestCase):
    def test_paid_brick_survives_disconnect(self):
        for j in r.CUTS:
            self.assertEqual(r.disk(BASE,j)["coal"],2)
            self.assertEqual(r.disk(BASE,j)["ports"],5)
        self.assertEqual(r.disk(BASE,"play")["held"],1)
        self.assertEqual(r.disk(BASE,"resume")["stored"],1)

    def test_duplicate_slot_and_wrong_route(self):
        raw=(BASE/"play.txt").read_text().splitlines()
        r.events(raw,"play")
        for text in ("LIVE reply unbound=4","LIVE reply bound=4","[Server] VERIFIED_MINED",
                     ",4,99999999,1,1,0,",",3,3,1,-2,-2,"):
            k=next(i for i,row in enumerate(raw) if text in row)
            with self.assertRaises(ValueError):
                r.events(raw[:k]+raw[k+1:],"play")

    def test_wrong_second_source_and_timing(self):
        raw=(BASE/"resume.txt").read_text().splitlines()
        r.events(raw,"resume")
        for text in (",0,3,1,2,0,","LIVE reply port=0 line=3"):
            k=next(i for i,row in enumerate(raw) if text in row)
            with self.assertRaises(ValueError):
                r.events(raw[:k]+raw[k+1:],"resume")
        with self.assertRaises(ValueError):
            r.events([s for s in raw if not s.startswith("LIVE signal=")],"resume")

    def test_corrupt_machines_and_routes(self):
        data=gzip.decompress((BASE/"play.dat").read_bytes())
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"broken.dat"
            for magic in (b"CH\x06\x01",b"CH\x06\x02"):
                raw=bytearray(data)
                raw[raw.index(magic)+8]^=1
                path.write_bytes(gzip.compress(raw))
                with self.assertRaisesRegex(ValueError,"CRC"): r.ledger(path)


if __name__=="__main__":
    unittest.main()
