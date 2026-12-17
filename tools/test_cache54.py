import tempfile
import unittest
from pathlib import Path

import cache54 as c


class CacheTest(unittest.TestCase):
    def test_first_divergence(self):
        rows=c.read(c.EXP/"runs/cache54-0.csv")
        policies={(t["policy"],t["delay"],t["op"]):t for t in c.predictions(rows)}
        self.assertEqual(len(policies),100)
        for delay in (0,1):
            for policy in ("same_cap","no_invalidation","same_slots"):
                self.assertTrue(policies[policy,delay,"grow"]["error"])
                self.assertFalse(policies[policy,delay,"alias_control"]["error"])
            self.assertTrue(policies["same_cap",delay,"last"]["error"])
            self.assertFalse(policies["same_cap",delay,"replace"]["skip"])
            self.assertFalse(policies["scan_now",delay,"detach"]["skip"])
            self.assertFalse(policies["canonical_now",delay,"alias_control"]["skip"])
            self.assertFalse(any(t["error"] for t in policies.values() if t["policy"]=="canonical_now"))
            self.assertFalse(any(t["error"] for t in policies.values() if t["policy"]=="scan_now"))

    def test_mutants(self):
        rows=c.read(c.EXP/"runs/cache54-0.csv")
        for op,k,v in [("two","rest26","empty"),("grow","taken","empty"),("detach","result","empty"),
                       ("replace","same_barrel",1),("first","slot0","empty")]:
            altered=[dict(t,**{k:v}) if t["op"]==op else t for t in rows]
            with self.subTest(op=op),self.assertRaises(ValueError):
                c.verify(altered)
        with self.assertRaises(ValueError):
            c.verify(rows[:-1])

    def test_rebuild(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            c.report(c.EXP,out)
            for name in ("policies.csv","summary.csv"):
                self.assertEqual((out/name).read_bytes(),(c.EXP/name).read_bytes())


if __name__=="__main__":
    unittest.main()
