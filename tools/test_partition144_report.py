import unittest
import partition144_report as r


class Retirement(unittest.TestCase):
    def test_ordered_escape(self):
        for j,c,rows,clock,enc,gc,_ in r.history.read(r.d.EXP,r.prior.driver(r.d)):
            local=j.endswith("C")
            r.history.overlay(rows,enc,list(r.history.clocks(clock,gc)))
            r.verify(rows,c,local)
            for at,key in ((544,"products"),(544,"retired"),(552,"products"),(520,"checks")):
                rows[at][key]+=1
                with self.assertRaises(ValueError):
                    r.verify(rows,c,local)
                rows[at][key]-=1


if __name__=="__main__":
    unittest.main()
