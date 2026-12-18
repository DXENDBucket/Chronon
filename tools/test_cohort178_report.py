import unittest

import cohort178_report as r

BASE=r.d.EXP/"runs"


class Timing(unittest.TestCase):
    def test_first_last_and_total(self):
        self.assertEqual([r.oracle(t,False) for t in (16,17,24,25,1033,1041)],
                         [0,900000,900000,1900000,127900000,128000000])
        self.assertEqual(r.oracle(17,True),999983)
        self.assertEqual(r.oracle(1033,True),127999872)

    def test_balance_is_not_enough(self):
        for j in ("0CP","0N","0SR"):
            rows,live=r.load(BASE,j)
            live[16]["total"]+=1
            live[16]["made"]+=1
            live[17]["made"]-=1
            with self.assertRaisesRegex(ValueError,"delivery at 17"):
                r.audit(rows,j)

    def test_veto(self):
        rows,active=r.load(BASE,"0CR")
        next(row for row in active if row["port"])["port"]=0
        with self.assertRaisesRegex(ValueError,"complete"): r.audit(rows,"0CR")

    def test_hot_line(self):
        rows,active=r.load(BASE,"0N")
        active[33]["held"]=0
        with self.assertRaisesRegex(ValueError,"holds"): r.audit(rows,"0N")

    def test_maps(self):
        disk=lambda j:r.persisted(BASE/(j+".dat"),j)
        self.assertEqual(disk("0CP")["mask_B"],12)
        self.assertEqual(disk("0SR")["mask_B"],125004)
        self.assertEqual(disk("0N")["cold_B"],127*12)


if __name__=="__main__":
    unittest.main()
