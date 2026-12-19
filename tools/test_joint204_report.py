import unittest
from unittest.mock import patch
import joint204_report as j


class Terminal(unittest.TestCase):
    def test_flip(self):
        for name in ("0R","1J","2D"):
            rows=j.ref.read(j.d.EXP/("runs/"+name+".csv.gz"))
            with patch.multiple(j.ref,FANS=j.d.old.FANS,MOVES=j.d.old.MOVES,expected=j.f.expected):
                j.audit(rows,name)
                for key in ["proof","intermediate","visits","callbacks","folds","rebuilds","sets"]:
                    with self.subTest(job=name,field=key):
                        rows[896][key]^=1
                        with self.assertRaises(ValueError):
                            j.audit(rows,name)
                        rows[896][key]^=1


if __name__=="__main__":
    unittest.main()
