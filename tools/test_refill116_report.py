import unittest

import refill116_report as r
from refill116_runs import EXP,JOBS
from test_cross61_report import rebuild


class Round116Test(unittest.TestCase):
    def test_missing_work(self):
        j=JOBS[1]
        rows=r.read(EXP)[j]
        disk=r.unpack(EXP/"runs",j)
        disk[1023]["progress"]=4
        with self.assertRaises(ValueError):
            r.verify(rows,disk)

    def test_rebuild(self):
        rebuild(r.report,EXP,1,self)


if __name__=="__main__":
    unittest.main()
