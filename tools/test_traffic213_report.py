import unittest
import traffic213_report as t

PATH=t.d.EXP/"runs"


class Receipts(unittest.TestCase):
    def test_all_queries(self):
        for j in ("0O","1O","2O"):
            rows,disk,series=t.one(PATH,j)
            self.assertEqual(disk["physical"],40960)
            self.assertEqual(len(series),26)
            self.assertEqual((series[0]["stone"],series[-1]["stone"]),(320,0))
            self.assertTrue(all(row["players"]==1 for row in rows))

    def test_stale(self):
        log=(PATH/"0O-timing.txt").read_text()
        receipts=(PATH/"0O-client.txt").read_text()
        rows=t.read(PATH/"0O.csv.gz")
        with self.assertRaisesRegex(ValueError,"replies"):
            t.inspect("0O",log,receipts.replace("320,0,512","316,0,512"),rows)
        with self.assertRaisesRegex(ValueError,"observable stock"):
            t.inspect("0O",log.replace("320,0,512","316,0,512"),
                      receipts.replace("320,0,512","316,0,512"),rows)

    def test_wrong_player(self):
        with self.assertRaisesRegex(ValueError,"clock"):
            t.b.audit(t.read(PATH/"1B.csv.gz"),"GQ",1)


if __name__=="__main__":
    unittest.main()
