import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import demo169_report as r
from demo169_report import d

DATA=d.EXP/"runs"


class Demo(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.home=Path(root.name).resolve()
        file=self.home/"chronon.py"
        file.write_text(d.build.runtime(),encoding="utf8")
        self.mod=d.controller(file)
        (self.home/"expected.json").write_text(d.build.expected())

    def world(self,job,idx):
        dest=self.home/"states"/f"{idx:032x}"
        world=dest/"world"
        (world/"region").mkdir(parents=True)
        (world/"data").mkdir()
        (world/"level.dat").write_bytes(b"placeholder")
        raw=(DATA/(job+".bin")).read_bytes()
        record=(512+(len(raw)+4095)//4096).to_bytes(4,"big")+bytes(8188)+raw
        (world/"region/r.0.0.mca").write_bytes(record)
        (world/"data/command_storage_chronon.dat").write_bytes((DATA/(job+".dat")).read_bytes())
        return dest

    def test_stale_corrupt(self):
        dest=self.world("transfer",1)
        eight=self.mod.publish(self.home,dest,8,None)
        nine=self.mod.publish(self.home,self.world("cancel",2),9,eight)
        with self.assertRaisesRegex(ValueError,"stale"):
            self.mod.publish(self.home,self.world("cancel",3),9,eight)
        self.assertEqual(nine,self.mod.current(self.home))
        path=self.home/"states"/nine["id"]/"world/level.dat"
        path.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError,"damaged"):
            self.mod.current(self.home)

    def test_admission(self):
        (self.home/"mods").mkdir()
        path=self.home/"mods/alpha.jar"
        path.write_bytes(b"a")
        lock=dict(format=1,version="1.21.1",files={"mods/alpha.jar":self.mod.digest(path)})
        (self.home/"eula.txt").write_text("eula=true\n")
        (self.home/"install.json").write_text(json.dumps(lock))
        self.assertEqual(self.mod.verify(self.home),lock)
        (self.home/"mods/extra.jar").write_bytes(b"b")
        with self.assertRaisesRegex(ValueError,"unregistered"):
            self.mod.verify(self.home)
        path.write_bytes(b"b")
        with self.assertRaisesRegex(ValueError,"changed"):
            self.mod.verify(self.home)

    def test_unpublished(self):
        path=self.world("transfer",1)
        for index,pattern in ((0,"inventory"),(1,"comparator"),(2,"deadline")):
            wrong=json.loads(d.build.expected())
            wrong[8][index]=wrong[7][0] if index==0 else 1
            (self.home/"expected.json").write_text(json.dumps(wrong))
            with self.assertRaisesRegex(ValueError,pattern):
                self.mod.publish(self.home,path,8,None)
            self.assertIsNone(self.mod.current(self.home))
        with self.assertRaisesRegex(ValueError,"phase"):
            self.mod.publish(self.home,path,9,None)

    def test_fault_and_order(self):
        events=json.loads((DATA/"manifest.json").read_text())["events"]
        for i,key,value in ((4,"stopped",True),(4,"chosen",events[4]["attempt"]),(5,"origin",events[4]["attempt"])):
            with patch.dict(events[i],{key:value}),self.assertRaises(ValueError):
                r.lineage(events)
        actual=(DATA/"transfer.txt").read_text().splitlines()
        actual[0],actual[1]=actual[1],actual[0]
        with self.assertRaisesRegex(ValueError,"line 1"):
            r.cold.trace("transfer",actual,7,8)


if __name__=="__main__":
    unittest.main()
