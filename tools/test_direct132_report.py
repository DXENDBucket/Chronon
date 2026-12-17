import unittest

import direct132_report as r


class Direct(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d=r.d
        cls.job="0A132C"
        cls.config=d.JOBS[cls.job]
        cls.rows=list(d.base.annotate(d.base.h.host.records(d.EXP/"runs"/(cls.job+"-ticks.csv.gz")),cls.config))

    def test_missing_delivery(self):
        r.verify(self.rows,self.config,"C")
        for step,name in ((15,"projected"),(16,"direct"),(16,"avoided"),(512,"restored"),(520,"direct")):
            with self.subTest(step=step,key=name):
                bad=list(self.rows)
                bad[step]={**bad[step],name:bad[step][name]+1}
                with self.assertRaisesRegex(ValueError,"transition"):
                    r.verify(bad,self.config,"C")

    def test_relabel(self):
        with self.assertRaisesRegex(ValueError,"transition"):
            r.verify(self.rows,self.config,"P")

    def test_unfinished(self):
        bad=[*self.rows[:-1],dict(self.rows[-1],pending=1)]
        with self.assertRaisesRegex(ValueError,"drain"):
            r.verify(bad,self.config,"C")


if __name__=="__main__":
    unittest.main()
