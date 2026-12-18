import unittest
import workshop_view as w


class WorkshopView(unittest.TestCase):
    def test_both_clocks(self):
        ticks,stock,jobs=w.dataset()
        self.assertEqual((len(ticks),len(stock),len(jobs)),(1161,1034,8))
        for i,(total,made,e,walls) in enumerate(ticks,1):
            self.assertEqual(total,stock[min(i,1033)][-1]*311295+stock[max(0,i-128)][-1])
            self.assertEqual(len(walls),6)
        for n,fence,seq in jobs.values():
            self.assertEqual(len(seq),n//(76*64))
            for step,x,z,count,*times in seq:
                self.assertGreater(count,0)
                self.assertEqual(sorted(times),times)
        pages=w.render()
        self.assertTrue(b"@DATA@" not in pages and b"https://" not in pages)
        self.assertEqual(pages,(w.ROOT/"docs/workshop.html").read_bytes())


if __name__=="__main__":
    unittest.main()
