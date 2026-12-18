import unittest
from unittest.mock import patch

import fleet173_report as r


class NativeBench(unittest.TestCase):
    def test_phase(self):
        for arm in "RS":
            raw=r.read(r.d.EXP/f"runs/0{arm}.csv.gz")
            data=r.active(raw)
            self.assertEqual(len(data),1161)
            self.assertEqual(data[-1]["made"],1)
            self.assertEqual(data[127]["total"],(311296-1)*14)
            for k,field in ((0,"held"),(127,"exceptions"),(128,"base"),(514,"total"),(-1,"made")):
                with patch.dict(data[k],{field:0}),self.assertRaises(ValueError):
                    r.active(raw)


if __name__=="__main__":
    unittest.main()
