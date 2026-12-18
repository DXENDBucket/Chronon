import gzip
from pathlib import Path
import tempfile
import unittest
import industrial188_report as r

BASE=r.d.EXP/"runs"


class Factory(unittest.TestCase):
    def test_mixed_generation(self):
        for j in r.CUTS:
            self.assertEqual(r.disk(BASE,j)["coal"],r.CUTS[j][2])
        self.assertEqual(r.ledger(BASE/"resume.dat"),r.ledger(BASE/"recovered.dat"))
        self.assertNotEqual(r.ledger(BASE/"interrupted.dat"),r.ledger(BASE/"recovered.dat"))

    def test_wrong_dock_stage_and_delay(self):
        for j,old,new in (("play",",0,99999999,0,0,1,0,1",",0,99999999,0,0,1,0,0"),
                          ("play",",3,3,1,-2,0,0,0,0,0,0,0,1,",",3,3,1,2,0,0,0,0,0,0,0,1,"),
                          ("resume",",0,3,1,2,0,",",0,3,1,1,0,"),
                          ("resume",",0,1\n",",0,0\n")):
            text=(BASE/(j+".txt")).read_text()
            r.events(text.splitlines(),j)
            if old.endswith("\n"):
                text="\n".join(row for row in text.splitlines()
                               if not (row.startswith("LIVE signal=") and row.endswith(",0,1")))
            else:
                self.assertIn(old,text)
                text=text.replace(old,new,1)
            with self.assertRaises(ValueError): r.events(text.splitlines(),j)

    def test_corrupt_counter(self):
        data=bytearray(gzip.decompress((BASE/"play.dat").read_bytes()))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"broken.dat"
            data[data.index(b"CH\x05\x01")+8]^=1
            path.write_bytes(gzip.compress(data))
            with self.assertRaisesRegex(ValueError,"CRC"): r.ledger(path)


if __name__=="__main__":
    unittest.main()
