import unittest
from unittest.mock import patch
import names163_report as r


class Variation(unittest.TestCase):
    def test_escape(self):
        tag=r.nbt.compound(r.gzip.decompress((r.d.EXP/"boundary/0A163C.dat").read_bytes()))
        for k in r.CUTS:
            t=tag[f"k{k}".encode()]
            if r.names(t,k):
                cells=[e for e in t[1][1] if b"CustomName" in e]
                with patch.dict(cells[0],{b"CustomName":cells[1][b"CustomName"]}),self.assertRaises(ValueError):
                    r.names(t,k)


if __name__=="__main__":
    unittest.main()
