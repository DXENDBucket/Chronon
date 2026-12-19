import unittest

import factory198_report as f


class Factory(unittest.TestCase):
    def test_all_attempts(self):
        for j in ("0P","0S"):
            rows=f.read(f.d.EXP/("runs/"+j+".csv.gz"))
            f.audit(rows,j)
            for field,step in (("checks",0),("hash",24),("coal",1),("records",656),("bricks",655)):
                with self.subTest(field=field):
                    rows[step][field]+=1
                    with self.assertRaises(ValueError):
                        f.audit(rows,j)
                    rows[step][field]-=1

    def test_spatial(self):
        spots=[f.d.dock(i) for i in range(64)]
        self.assertEqual(len(set(spots)),64)
        self.assertEqual(len({(x+offset,y,z) for x,y,z in spots for offset in range(-1,3)}),256)


if __name__=="__main__":
    unittest.main()
