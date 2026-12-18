import unittest
import record176_report as r


class Records(unittest.TestCase):
    def test_match(self):
        self.assertEqual(r.crc32c(b"123456789"),0xe3069283)
        a,b=[next(r.frames(r.d.EXP/f"56/frames/56A176{k}.bin"))[-1] for k in "PC"]
        self.assertEqual(r.compare(a,b,0,0)["entries"],19456)
        with self.assertRaises(ValueError):
            r.compare(a,b.replace(b"minecraft:barrel",b"minecrafx:barrel",1),0,0)
        with self.assertRaises(ValueError): r.compare(a,b+b"\0",0,0)


if __name__=="__main__":
    unittest.main()
