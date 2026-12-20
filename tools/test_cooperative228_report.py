"""Negative checks after deliberately bypassing archive hashes."""
from pathlib import Path
import re
import shutil
import tempfile
import unittest

import cooperative228_report as r

ROOT=r.d.EXP/"runs"


def rows(stage):
    return (ROOT/f"{stage}.txt").read_text(encoding="ascii").splitlines()


class Cooperative(unittest.TestCase):
    def test_original_and_replayed_refill(self):
        original=r.d.lab.ROOT/"experiments/222/runs/resume.txt"
        self.assertEqual(r.intermediate(original.read_text(encoding="ascii").splitlines()),296)
        lines=rows("resume")
        t=r.intermediate(lines)
        i=next(i for i,s in enumerate(lines) if s.startswith(f"LIVE dispatch={t},0,"))
        # Hide the extra slate in warehouse 5 for one read, leaving final balances intact.
        lines[i]=lines[i][:-3]+"1,3"
        with self.assertRaises(ValueError): r.intermediate(lines)
        with self.assertRaises(ValueError): r.old.events(lines,1)

    def test_corrupt_snapshot(self):
        cases=[(" req=1 "," rev=1 "," rev=2 "),(" req=1 "," seen=-1 "," seen=0 "),
               (" req=1 "," sync=0 "," sync=1 "),(" req=21 "," req=21 "," req=19 "),
               (" req=19 "," chunk=1,0 "," chunk=0,0 ")]
        for find,src,dst in cases:
            with self.subTest(change=src):
                lines=rows("contest")
                i=next(i for i,s in enumerate(lines) if find in s and src in s)
                lines[i]=lines[i].replace(src,dst)
                with self.assertRaises(ValueError): r.inspect(lines,"contest")

    def test_stale_wave(self):
        lines=rows("contest")
        i=next(i for i,s in enumerate(lines) if " req=13 " in s and " out=-3 " in s)
        lines[i]=re.sub(r" wave=(\d+) ",lambda m:f" wave={int(m[1])-8} ",lines[i])
        with self.assertRaises(ValueError): r.inspect(lines,"contest")

    def test_last_slate(self):
        lines=rows("contest")
        i=next(i for i,s in enumerate(lines) if s.startswith("LIVE dispatch=") and ",2,0,5,7,0,2,1,-1,0,-3," in s)
        lines[i]=lines[i].replace(",0,-3,",",0,2,")
        with self.assertRaises(ValueError): r.events(lines,"contest")

    def test_comparator(self):
        lines=rows("contest")
        i=next(i for i,s in enumerate(lines) if s.startswith("LIVE signal=") and s.endswith(",2,1"))
        t,_,_=r.numbers(lines[i])
        lines[i]=f"LIVE signal={t+1},2,1"
        with self.assertRaisesRegex(ValueError,"comparator delay"): r.events(lines,"contest")

    def test_lost_wave(self):
        lines=rows("disabled")
        middle=[r.numbers(s)[0] for s in lines if s.startswith("LIVE pipes=")][1]
        lines=[s for s in lines if not re.match(r"LIVE \w+="+str(middle)+",",s)]
        with self.assertRaises(ValueError): r.events(lines,"disabled")

    def test_ticket_observers(self):
        legacy=r.ticket(rows("ticket-legacy"),"legacy")
        peek=r.ticket(rows("ticket-peek"),"peek")
        normal=r.ticket(rows("ticket-normal"),"normal")
        self.assertIsNone(legacy["first_unloaded"])
        self.assertIsNotNone(peek["first_unloaded"])
        self.assertIsNotNone(normal["first_unloaded"])
        with self.assertRaises(ValueError): r.ticket(rows("ticket-legacy"),"peek")
        with self.assertRaises(ValueError): r.ticket(rows("ticket-normal"),"peek")

    def test_wrong_checkpoint(self):
        with tempfile.TemporaryDirectory() as name:
            home=Path(name)
            for suffix in (".bin","-1.bin","-2.bin","-remote.bin",".dat"):
                shutil.copyfile(ROOT/("cold"+suffix),home/("cold"+suffix))
            r.disk(home,"cold")
            shutil.copyfile(ROOT/"restart.bin",home/"cold.bin")
            with self.assertRaises(ValueError): r.disk(home,"cold")


if __name__=="__main__":
    unittest.main()
