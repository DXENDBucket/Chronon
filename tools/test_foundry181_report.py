import gzip
from pathlib import Path
import tempfile
import unittest
import foundry181_report as r

BASE=r.d.EXP/"runs"


class Recovery(unittest.TestCase):
    def test_roll_back(self):
        for j in r.CUTS:
            self.assertEqual(r.disk(BASE,j)["paid"],r.CUTS[j][0])
        self.assertEqual(r.ledger(BASE/"resume.dat"),r.ledger(BASE/"recovered.dat"))
        self.assertNotEqual(r.ledger(BASE/"interrupted.dat"),r.ledger(BASE/"recovered.dat"))

    def test_wrong_order_and_delay(self):
        for j,match in (("play",",0,99999999,0,0,1,0,1"),("resume",",3,1")):
            rows=(BASE/(j+".txt")).read_text().splitlines()
            r.events(rows,j)
            first=next(i for i,x in enumerate(rows) if x.endswith(match))
            with self.assertRaises(ValueError):
                r.events(rows[:first]+rows[first+1:],j)

    def test_corrupt_words(self):
        data=bytearray(gzip.decompress((BASE/"play.dat").read_bytes()))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"broken.dat"
            data[data.index(b"CH\x04\x01")+8]^=1
            path.write_bytes(gzip.compress(data))
            with self.assertRaisesRegex(ValueError,"CRC"): r.ledger(path)


if __name__=="__main__":
    unittest.main()
