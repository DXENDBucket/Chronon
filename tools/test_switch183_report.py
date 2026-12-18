import unittest

import switch183_report as r

BASE=r.d.EXP/"runs"


class Prediction(unittest.TestCase):
    def test_oscillation(self):
        cases,received=r.reference()
        # After four changes, every alternating bank avoids the extra host check on occupied inputs.
        for i in range(16*5+4,16*6):
            self.assertEqual(cases[i][:4],(4096,4096,4096,4096))
        self.assertEqual(sum(received),401408)
        self.assertEqual(sum(row[2] for row in cases[-16:]),0)

    def test_stale_hint_and_identity(self):
        rows=r.read(BASE/"0A.csv.gz")
        r.audit(rows,"A")
        for key in ("shortcuts","hash","records","sent","taken","production"):
            i=896
            rows[i][key]+=1
            with self.assertRaises(ValueError): r.audit(rows,"A")
            rows[i][key]-=1

    def test_no_residual_credit(self):
        for arm in r.MODES:
            meta,ids,cold=r.ledger(BASE/("0"+arm+".dat"))
            self.assertEqual(cold,())
            self.assertEqual(meta[-2:],(401408,401408))


if __name__=="__main__":
    unittest.main()
