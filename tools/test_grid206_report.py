import unittest
import grid206_report as g


class Copper(unittest.TestCase):
    def test_geometry(self):
        for size in (64,512,1024):
            cores=set()
            for i in range(size):
                x,y,z=g.d.dock(size,i)
                self.assertNotIn((x,y,z),cores)
                cores.add((x,y,z))
                if i>=size//2:
                    self.assertIn((x,y,z-16),cores)
            self.assertEqual(len(cores),size)

    def test_redstone(self):
        self.assertEqual(g.coupled(g.d.EXP/"coupled")["delivered"],1928)

    def test_change(self):
        for j in ("64-0S","1024-1O"):
            rows,stock=g.one(g.d.EXP/"runs",j)
            for key in ("players","hash","active","payload","checks","stateCalls","sent","probes","blocked","groups"):
                with self.subTest(job=j,key=key):
                    rows[128][key]^=1
                    with self.assertRaises(ValueError):
                        g.audit(rows,j,stock["ports"])
                    rows[128][key]^=1


if __name__=="__main__":
    unittest.main()
