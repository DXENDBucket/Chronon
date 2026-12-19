import unittest

import phase200_report as p


class Inputs(unittest.TestCase):
    def test_scope_nesting(self):
        for mode,field in [("1P","save_ns"),("0S","players_n"),("3S","seq"),("2P","cycles")]:
            with self.subTest(job=mode):
                rows=p.read(p.d.EXP/f"runs/{mode}.csv.gz")
                p.audit(rows,mode)
                rows[300][field]=-1
                with self.assertRaises(ValueError):
                    p.audit(rows,mode)

    def test_clock_displacement(self):
        for suffix in "PS":
            waves=[]
            for prefix in "123":
                rows=p.read(p.d.EXP/("runs/"+prefix+suffix+".csv.gz"))
                top=max(rows,key=lambda r:r["players_B"])
                self.assertEqual(top["seq"],601)
                self.assertGreater(top["players_B"],100000)
                waves.append(top["step"])
                if suffix=="P":
                    self.assertGreaterEqual(sum(x["save_B"]>=1000000 for x in rows),2)
            self.assertGreater(min(waves[:2])-waves[-1],48)


if __name__=="__main__":
    unittest.main()
