from unittest.mock import patch
import unittest

import lease151_report as r


class Three(unittest.TestCase):
    def test_loan(self):
        rows=(r.d.EXP/"runs/Cwhole.txt").read_text(encoding="ascii").splitlines()
        with patch.multiple(r.prior,HEADER=r.HEADER,model=r.model):
            ticks,loads=r.verify("Cwhole",rows)
            self.assertEqual((ticks[7]["a"],ticks[7]["b"]),(4,3))
            self.assertEqual(sum(v["refresh"] for v in loads),8)
            for key in ("SH native=", "SH refresh=", "SH expired=", "SH acquire=", "SH inspect="):
                at=next(i for i,s in enumerate(rows) if s.startswith(key))
                with self.subTest(key=key),self.assertRaises(ValueError):
                    r.verify("Cwhole",rows[:at]+rows[at+1:])
            # A stale cached B input would create a cobblestone when B consumes its next input.
            bad=[s.replace("SH op=0/P1/4/3/2/3","SH op=0/P1/4/4/2/3") for s in rows]
            with self.assertRaises(ValueError):
                r.verify("Cwhole",bad)


if __name__=="__main__":
    unittest.main()
