import unittest
from unittest.mock import patch
import window211_report as w


class ScopeWindow(unittest.TestCase):
    def test_scoped_and_opaque(self):
        with patch.multiple(w.ref,FANS=w.d.j.old.FANS,MOVES=w.d.j.old.MOVES,expected=w.f.expected):
            for mode in "FPWD":
                j="0"+mode
                rows=w.ref.read(w.d.EXP/"runs"/(j+".csv.gz"))
                w.audit(rows,j)
                for i,key in ((893,"queries"),(893,"touched"),(893,"proof"),(893,"sets"),(896,"rereads"),
                              (896,"intermediate"),(896,"rebuilds"),(897,"mode")):
                    with self.subTest(j=j,i=i,k=key):
                        rows[i][key]^=1
                        with self.assertRaises(ValueError):
                            w.audit(rows,j)
                        rows[i][key]^=1


if __name__=="__main__":
    unittest.main()
