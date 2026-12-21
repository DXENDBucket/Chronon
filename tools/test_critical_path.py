"""Offline regression cases for mailbox service, admission, and walking observations."""
from collections import defaultdict
from pathlib import Path
import unittest
from unittest.mock import patch

import cell303_report as cells
import queue302_report as queue
import walking305_report as walk
from revision290_report import rows

EXP=Path(__file__).resolve().parents[1]/"experiments"


class TimeBoundaries(unittest.TestCase):
    def setUp(self):
        self.slot=dict(box=2,seq=2,x=2,z=-1,request=50,queued=55,issued=91,start=93,enter=95,exit=99,
                       returned=110,io=8,source=4)
        self.turns={(2,2):dict(self.slot,kind=1,enter=94,exit=98,stop=104),
                    (2,1):dict(issued=20,start=32,enter=40,exit=80,stop=93,kind=5,x=31,z=37,cycles=17)}

    def test_grant_preceding_request(self):
        self.slot.update(issued=30,start=45)
        self.assertEqual(queue.prev.phases(self.slot,50,110),[0,0,45,4,11])

    def test_clip_only_once(self):
        self.assertEqual(queue.prev.phases(self.slot,57,96),[34,2,2,1,0])

    def test_previous_write(self):
        r,=queue.preceding(self.turns,self.slot,45,110)
        self.assertEqual((r["length"],r["front"],r["after_submit"],r["rest"]),(41,30,25,11))
        r,=queue.preceding(self.turns,self.slot,60,72)
        self.assertEqual((r["length"],r["after_submit"]),(12,12))

    def test_cross_owner(self):
        self.turns[2,2]["source"]=9
        with self.assertRaisesRegex(ValueError,"consumer"):
            list(queue.preceding(self.turns,self.slot,45,110))

    def test_overlapping_owner(self):
        self.turns[2,1]["exit"]=92
        with self.assertRaisesRegex(ValueError,"overlap"):
            list(queue.preceding(self.turns,self.slot,45,110))

    def test_unobserved_predecessor(self):
        self.turns[2,1]["issued"]=61
        self.turns[2,1]["start"]=65
        self.turns[2,1]["enter"]=69
        with self.assertRaisesRegex(ValueError,"unmatched"):
            list(queue.preceding(self.turns,self.slot,45,110))


class OriginalOrder(unittest.TestCase):
    def setUp(self):
        self.data=rows(EXP/"303/runs/E-proof.csv")
        cells.evidence(self.data,"E")

    def test_revoke_before_next_position(self):
        row=next(r for r in self.data if r["revoked"]=="32")
        row["served"]=row["possible"]="32"
        with self.assertRaisesRegex(ValueError,"capacity"):cells.evidence(self.data,"E")

    def test_unknown_storage(self):
        row=next(r for r in self.data if r["reason"]=="no_header")
        row["served"]=row["possible"]="1"
        with self.assertRaisesRegex(ValueError,"capacity"):cells.evidence(self.data,"E")

    def test_pending(self):
        next(r for r in self.data if r["reason"]=="pending")["eligible"]="1"
        with self.assertRaisesRegex(ValueError,"admission"):cells.evidence(self.data,"E")

    def test_skipped_position(self):
        self.data[0]["total"]="1023"
        with self.assertRaisesRegex(ValueError,"scan"):cells.evidence(self.data,"E")

    def test_late_and_early(self):
        records=rows(EXP/"303/runs/E-cases.csv")
        for i in [1,31,32,33,511,512,1023]:
            for shift,results in [(0,"111"),(1,"001")]:
                self.assertEqual("".join(r["result"] for r in records if r["case"]==f"write_{i}_{shift}"),results)


class Confirmation(unittest.TestCase):
    def test_fast_read_can_lose_the_click(self):
        data=rows(EXP/"304/first.csv")
        def one(job):
            r,=[r for r in data if r["job"]==job and r["cycle"]=="1" and r["x"]=="64"]
            return r
        b,e=one("2BM"),one("3BM")
        self.assertLess(int(e["sync"]),int(b["sync"]))
        self.assertEqual((b["saved"],e["saved"],e["status"]),("1","0","awaiting"))
        self.assertTrue(int(e["send"])<int(e["position"])<int(e["entry"])<
                        int(e["processed"])<int(e["needed"]))
        self.assertEqual(int(e["delta"]),int(e["needed"])-int(e["entry"]))


class Walking(unittest.TestCase):
    def test_missing_peer(self):
        path=EXP/"305/runs"
        def read(f):
            records=rows(f)
            if f.name.endswith("-time.csv"):
                for r in records:r["players"]="1"
            return records
        with patch.object(walk,"rows",read),self.assertRaisesRegex(ValueError,"both players"):
            walk.clock(defaultdict(list),path,"P0")


if __name__=="__main__":unittest.main()
