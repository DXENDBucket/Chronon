import unittest
import columns134_report as r


class Visible(unittest.TestCase):
    def test_control(self):
        raw=(r.d.EXP/"runs/counter.txt").read_text()
        r.witness(raw)
        for old,new in (("next=7","next=6"),("prev=1","prev=0"),("expired=1","expired=0"),("cancel=2","cancel=0")):
            with self.assertRaises(ValueError):
                r.witness(raw.replace(old,new))

    def test_no_byte_carry(self):
        low=0x0101010101010101
        for n in range(65):
            self.assertEqual((((low*n+127*low)>>7)&low),low*int(n>0))
            self.assertEqual(((low*n>>6)&low),low*int(n==64))
        for p in range(9):
            self.assertEqual((((p+1)*low>>3)&low),low*int(p>=7))


if __name__=="__main__":
    unittest.main()
