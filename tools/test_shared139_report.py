import tempfile
import unittest
from pathlib import Path
from shutil import copyfile

import shared139_report as r

RUNS=r.d.EXP/"runs"


class SharedSlots(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            r.report(r.d.EXP,out)
            for name in ("summary.csv","ticks.csv"):
                self.assertEqual((r.d.EXP/name).read_bytes(),(out/name).read_bytes())

    def test_hidden_pulse(self):
        p=(RUNS/"Pwhole.txt").read_text().splitlines()
        u=(RUNS/"Uwhole.txt").read_text().splitlines()
        r.compare(r.observations(p,"inventory"),r.observations(u,"inventory"),"same")
        with self.assertRaisesRegex(ValueError,"notice"):
            r.compare(r.observations(p,"watched"),r.observations(u,"watched"),"counterexample")
        self.assertIn("SH done=3 signal=1",p)
        self.assertIn("SH done=3 signal=0",u)

    def test_same_final_inventory(self):
        raw=(RUNS/"Cwhole.txt").read_text()
        for needle,replacement in (
            ("SH read=1/1","SH read=1/0"),
            ("SH watch=1/0","SH watch=1/1"),
            ("SH op=1/X1/","SH op=1/P1/"),
            ("SH notice=0 signal=0\n",""),
            ("SH inspect=1/1/1","SH inspect=1/0/0"),
            ("SH done=3 signal=1","SH done=3 signal=0"),
            ("SH op=0/D/5/6/0/1","SH op=0/D/5/6/1/0"),
            ("SH write=1/2/2","SH write=1/2/1"),
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle,raw)
                with self.assertRaisesRegex(ValueError,"Cwhole line"):
                    r.trace("Cwhole",raw.replace(needle,replacement,1).splitlines())

    def test_stale_flush(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for stale in (".bin",".dat"):
                for suffix in (".bin",".dat"):
                    source="Ccut" if suffix==stale else "Cresume"
                    copyfile(RUNS/(source+"-flush"+suffix),root/("checkpoint"+suffix))
                with self.assertRaisesRegex(ValueError,"barrel|storage"):
                    r.disk(root,"checkpoint",18)


if __name__=="__main__":
    unittest.main()
