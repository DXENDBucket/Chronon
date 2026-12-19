"""No Minecraft installation or player file needed. Use the sanitized experiment artifacts only."""
import gzip
from pathlib import Path
import tempfile
import unittest

import epoch203_report as r


class EpochChecks(unittest.TestCase):
    def setUp(self):
        self.base=Path(__file__).resolve().parents[1]/"experiments/203/runs"
        self.path=self.base/"normal"

    def test_both_recordings(self):
        for mode in ("normal","sprint"):
            with self.subTest(mode=mode):
                _,t=r.analyze(self.base/mode,mode)
                self.assertEqual([x["transfers"] for x in t["audit"]],[3,0])
                self.assertEqual(sum(x["same"] for x in t["mix"]),4)
                self.assertEqual(len(t["mix"]),64)
                for row in t["mix"]:
                    if row["same"]: self.assertTrue(row["balanced"])
                self.assertTrue(any(not x["same"] and x["balanced"] for x in t["mix"]))
                surplus={(x["ledger"],x["physical"],x["player"]):x["stone_surplus"] for x in t["mix"]}
                self.assertEqual(surplus["player","barrel","player"],1)
                self.assertEqual(surplus["player","player","barrel"],-1)

    def test_wrong_player(self):
        with self.assertRaisesRegex(ValueError,"carried"):
            r.d.validate(self.path,"barrel",[0,1])
        with self.assertRaisesRegex(ValueError,"carried"):
            r.d.validate(self.path,"player",[0,0])

    def test_archived_counterexample(self):
        # Only pin the checked-in evidence. A fresh run may finish the region write earlier.
        for mode,match,surplus in (("normal","player",0),("sprint","barrel",1)):
            path=self.base/mode
            _,tables=r.analyze(path,mode)
            sample,=tables["natural"]
            self.assertEqual((sample["player"],sample["surplus"]),(1,surplus))
            self.assertEqual((path/"natural.bin").read_bytes(),(path/(match+".bin")).read_bytes())
            self.assertEqual(tables["audit"][1]["placement_probe"],"observed" if mode=="normal" else "missed")
            self.assertEqual(tables["stock"][-1]["placed"],1)

    def test_wrong_ledger(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)
            for ext,stage in (("bin","barrel"),("dat","held")):
                (f/("barrel."+ext)).write_bytes((self.path/(stage+"."+ext)).read_bytes())
            with self.assertRaisesRegex(ValueError,"ledger"):
                r.d.validate(f,"barrel",[0,0])

    def test_missing_wave_or_comparator_delay(self):
        original=gzip.decompress((self.path/"play.txt.gz").read_bytes()).decode("ascii").splitlines()
        lines=original.copy()
        lines.remove(next(l for l in lines if l.startswith("LIVE move=")))
        with self.assertRaises(ValueError): r.replay(lines,"play")
        lines=original.copy()
        signal=next(l for l in lines if l.startswith("LIVE signal=") and l.endswith(",2,1"))
        lines[lines.index(signal)]="LIVE signal=1,2,1"
        with self.assertRaisesRegex(ValueError,"comparator"):
            r.replay(lines,"play")

    def test_timing_cannot_hide_wait(self):
        lines=gzip.decompress((self.path/"ticks.csv.gz").read_bytes()).decode("ascii").splitlines()
        i=next(i for i,l in enumerate(lines) if ",held," in l)
        row=lines[i].split(",")
        row[2]=row[-2]
        lines[i]=",".join(row)
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)
            (f/"ticks.csv.gz").write_bytes(gzip.compress("\n".join(lines).encode("ascii")))
            with self.assertRaisesRegex(ValueError,"timing"):
                r.timing(f,"normal")


if __name__=="__main__":
    unittest.main()
