import json
import unittest

import parallel179_report as r


class PrepPool(unittest.TestCase):
    def test_both_modes(self):
        data=r.d.EXP/"56"
        extra=json.loads((data/"runs/manifest.json").read_text())["extra"]
        for j in r.d.Trial(56).JOBS:
            pool=extra[j]["pool"]
            raw=r.base.read(data/"requests"/(j+".csv.gz"))
            wire=sum(t["bytes"] for t in raw if t["kind"]>=2)
            r.verify(j,pool,wire)
            for key in ("used","workers","offered","invalid","rejected"):
                with self.assertRaises(ValueError):
                    r.verify(j,{**pool,key:pool[key]+1},wire)
            if j.endswith("C"):
                for key,value in (("high",13),("verify",0),("packed",wire)):
                    with self.assertRaises(ValueError):
                        r.verify(j,{**pool,key:value},wire)

    def test_boundary(self):
        self.assertEqual(r.d.CAPACITY,12)
        self.assertEqual(len(r.d.Trial(56).JOBS),6)
        with self.assertRaises(ValueError): r.d.Trial(64)


if __name__=="__main__":
    unittest.main()
