from pathlib import Path
import unittest

import play172_report as r

RUNS=r.d.EXP/"runs"


class Workshop(unittest.TestCase):
    def test_actual_cuts(self):
        self.assertEqual(r.disk(RUNS,"play")["items"],7)
        self.assertEqual(r.disk(RUNS,"cold")["items"],8)
        self.assertEqual(r.stock(1033),(0,0,0,0,128))
        self.assertEqual(r.stock(1025),(0,0,0,1,127))

    def test_event_order_and_timing(self):
        raw=(RUNS/"play.txt").read_text().splitlines()
        r.trace(raw,"play")
        sig=next(l for l in raw if l.startswith("LIVE signals=") and l.endswith(",1,0"))
        changed=sig.replace(sig.split("=")[1].split(",")[0],str(int(sig.split("=")[1].split(",")[0])+1))
        event=next(l for l in raw if ",0,finish,2,3" in l)
        for orig,bad in ((sig,changed),(event,event.replace("2,3","2,4")),("[Server] PROOF_OPEN",""),
                         (raw[0],raw[1])):
            with self.assertRaises(ValueError):
                r.trace([bad if line==orig else line for line in raw],"play")

    def test_corrupt_fleet(self):
        import gzip,tempfile
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"fault.dat"
            data=bytearray(gzip.decompress((RUNS/"play.dat").read_bytes()))
            data[data.index(b"CH2\x01")+23]^=1
            file.write_bytes(gzip.compress(data))
            with self.assertRaisesRegex(ValueError,"output mass"): r.state(file)


if __name__=="__main__":
    unittest.main()
