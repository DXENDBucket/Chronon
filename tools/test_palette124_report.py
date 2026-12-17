import unittest
import palette124_report as r


class Palette(unittest.TestCase):
    def test_shared_key_and_empty_source(self):
        self.assertEqual(r.counts(32,True),(1725,3))
        self.assertEqual(r.counts(31,True),(1724,4))
        self.assertEqual(r.counts(40,False),(190,2))

    def test_no_reordering(self):
        record=next(r.bodies(r.d.EXP/"runs",r.d.JOBS[0]))
        with self.assertRaises(ValueError):
            r.compare(record,(*record[:4],record[4][::-1]))
        self.assertEqual(r.compare(record,record),(1,1))


if __name__=="__main__":
    unittest.main()
