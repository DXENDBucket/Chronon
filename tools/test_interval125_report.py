import unittest
import interval125_report as r


class Interval(unittest.TestCase):
    def test_interval(self):
        row=dict(progress=5,cool=3,raw_work=0,raw_cool=8,time=330,raw_time=325,updated=1)
        self.assertEqual(r.check_clock(row),1)
        for changes in (dict(raw_time=324),dict(cool=4),dict(progress=6)):
            with self.assertRaises(ValueError):
                r.check_clock(row|changes)

    def test_reordered_input(self):
        row=dict(press=2,pipe=1,before=1,after=2,entering=2,leaving=1,shared=0,turns=0,fast=0,bulk=0)
        r.cold([row])
        with self.assertRaises(ValueError):
            r.cold([row|dict(entering=1,leaving=0)])

    def test_early_visibility(self):
        rows=r.prev.h.host.records(r.d.EXP/"runs/2A125C.csv.gz")
        r.challenge(rows,True)
        rows[16*1024]["seen"]=7
        with self.assertRaises(ValueError):
            r.challenge(rows,True)


if __name__=="__main__":
    unittest.main()
