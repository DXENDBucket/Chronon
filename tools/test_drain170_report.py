import unittest

import drain170_report as r
from test_blast158_report import table


class Drain(unittest.TestCase):
    def test_cover(self):
        job,=table(r.d.EXP,"work")
        self.assertEqual(int(job["made"]),int(job["moved"]))
        self.assertEqual(int(job["made"]),1024*128)
        for field in ("pipe_exit","press_exit"):
            self.assertEqual(int(job[field]),1024)
        rows=r.d.batch.h.host.records(r.d.EXP/"runs/0A170C-ticks.csv.gz")
        for k,key in ((1024,"pipe_exit"),(1025,"projected"),(1032,"press_exit"),(1032,"made")):
            with unittest.mock.patch.dict(rows[k],{key:0}),self.assertRaises(ValueError):
                list(r.d.annotate(rows,r.d.JOBS["0A170C"]))

    def test_terminal_witness(self):
        ref=r.small.read(r.small.old.d.EXP/"boundary/0A149P.dat")
        for k in (1024,1032):
            raw=r.small.read(r.d.EXP/"boundary/0A170C.dat")
            raw[f"{k}_1_-1_pipe".encode()]=raw[b"16_1_-1_pipe"]
            with self.assertRaisesRegex(ValueError,"callback"):
                r.small.compare(raw,ref,"C")


if __name__=="__main__":
    unittest.main()
