import csv
from collections import defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import life236_report as q


class LifeTest(unittest.TestCase):
    def test_all(self):
        with TemporaryDirectory() as tmp:
            out=Path(tmp)
            q.report(q.d.EXP,out)
            for f in out.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(q.d.EXP/f.name).read_bytes(),f.name)
            with (out/"leases.csv").open() as f:
                main=[r for r in csv.DictReader(f) if r["stage"]=="5"]
            self.assertEqual([int(r["failed"]) for r in main],[44716177,0,55276796])
            for r in main:
                self.assertEqual((r["revive"],r["pending"],r["acq"],r["rel"]),("0",)*4)

    def test_wrong_generation(self):
        with self.assertRaisesRegex(Exception,"epoch"):
            q.replay(defaultdict(list),"trial",["1,1,issue,1,1,2,3,1,0,0","1,2,revive,1,2,2,3,1,0,0"],[])

    def test_forged_commit(self):
        with self.assertRaisesRegex(Exception,"pending remove"):
            q.replay(defaultdict(list),"trial",["1,1,issue,1,1,2,3,1,0,0","1,2,revive,1,1,2,3,1,0,0",
                "1,3,ready,1,1,2,3,1,1,1"],[])

    def test_bad_claim(self):
        with self.assertRaisesRegex(Exception,"claim area"):
            q.replay(defaultdict(list),"trial",["1,1,issue,1,1,2,3,1,0,0","1,2,revive,1,1,2,3,1,0,0",
                "1,3,task,5,0,14,4,11,11,0","1,4,acq,1,1,2,3,5,1,0"],[])


if __name__=="__main__":
    unittest.main()
