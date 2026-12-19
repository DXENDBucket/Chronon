import gzip
from pathlib import Path
import shutil
import tempfile
import unittest

import cut195_report as r

RAW=r.d.EXP/"runs"


class Cuts(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)
        self.player=(RAW/"seed.dat").exists()
        if self.player:
            for ext in (".bin",".dat"):
                shutil.copyfile(RAW/("seed"+ext),self.path/("seed"+ext))

    def test_wrong_directory(self):
        shutil.copyfile(RAW/"check.dat",self.path/"release.dat")
        with self.assertRaisesRegex(ValueError,"directory"):
            r.inspect(self.path,"release",self.player)

    def test_stale_barrel(self):
        shutil.copyfile(RAW/"release.bin",self.path/"held.bin")
        shutil.copyfile(RAW/"held.dat",self.path/"held.dat")
        with self.assertRaisesRegex(ValueError,"output"):
            r.inspect(self.path,"held",self.player)

    def test_wrong_frame(self):
        shutil.copyfile(RAW/"held.csv.gz",self.path/"held.csv.gz")
        shutil.copyfile(RAW/"release-auto.bin",self.path/"held-auto.bin")
        with self.assertRaisesRegex(ValueError,"region frame"):
            r.timeline(self.path,"held")

    def test_missing_comparator_transition(self):
        with gzip.open(RAW/"release.txt.gz","rt",encoding="ascii") as f:
            logs=f.read().splitlines()
        logs=[s for s in logs if not (s.startswith("LIVE signal=") and s.endswith(",5,1"))]
        with gzip.open(self.path/"release.txt.gz","wt",encoding="ascii") as f:
            f.write("\n".join(logs))
        with self.assertRaisesRegex(ValueError,"timing"):
            r.audit(self.path,"release",self.player)

    def test_round_trip(self):
        for name in r.SESSIONS:
            row=r.inspect(RAW,name,self.player)
            self.assertEqual(row["paid"],row["held"]+row["barrel"])
        for name in r.SESSIONS:
            r.audit(RAW,name,self.player)

    def test_archived_autosave_does_not_imply_consistency(self):
        for fresh,aged in (("runs","aged"),("player","player-aged")):
            fast=r.analyze(RAW.parent/fresh)
            slow=r.analyze(RAW.parent/aged)
            self.assertEqual([(s["aligned"],s["pre_transfer"]) for s in fast["save"]],[(0,1),(0,1)])
            self.assertEqual([(s["aligned"],s["pre_transfer"]) for s in slow["save"]],[(1,0),(1,0)])
            self.assertEqual(next(s["surplus"] for s in fast["pairing"] if
                s["native"]==s["physical"]=="release-auto"),-1)
            self.assertEqual(next(s["surplus"] for s in fast["pairing"] if
                s["native"]=="held-auto" and s["physical"]=="release"),1)


if __name__=="__main__":
    unittest.main()
