from pathlib import Path
import unittest

import loop214_report as r

PATH=r.d.EXP/"runs"


class Period(unittest.TestCase):
    def test_bounds(self):
        for j in ("0S","0O","0M","1A","2N"):
            with self.subTest(job=j):
                rows,loop,stock,requests=r.one(PATH,j)
                self.assertEqual(stock["physical"],40960)
                self.assertEqual(sum(t["span"] for t in loop),loop[-1]["start"]+loop[-1]["span"])
                self.assertEqual(len(requests),26 if j[-1]=="O" else 0)

    def test_fail_closed(self):
        rows,loop,_,requests=r.one(PATH,"0O")
        for key in ("start","idle","task_matched","chunk_hits","connection_n","player_n","engine","idle_n"):
            with self.subTest(key=key):
                original=loop[412][key]
                loop[412][key]=10**10
                with self.assertRaises(ValueError):
                    r.validate(rows,loop,"0O",1,requests)
                loop[412][key]=original
        requests[1].update(inside=0,ns=10**10)
        with self.assertRaisesRegex(ValueError,"request"):
            r.validate(rows,loop,"0O",1,requests)

    def test_jfr(self):
        rows,loop,_,_=r.one(PATH,"0J")
        points=list(r.frames(PATH/"0J-jfr.csv.gz",loop))
        self.assertEqual(len(points),768)
        self.assertTrue(all(0<=p["gc"]<=p["jfr"] for p in points))
        self.assertGreater(sum(p["compiling"] for p in points),0)
        self.assertGreater(sum(p["park"] for p in points),0)


if __name__=="__main__":
    unittest.main()
