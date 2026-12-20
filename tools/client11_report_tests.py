"""Alter observations after the file digests have been checked; contradictions must still fail."""
import json
import re
import shutil
import tempfile
import unittest
from pathlib import Path
import client11_report as r

BASE=r.d.EXP/"runs"


class Replay(unittest.TestCase):
    def setUp(self):
        self.rows=(BASE/"visit.txt").read_text(encoding="ascii").splitlines()
        self.clients=json.loads((BASE/"manifest.json").read_text(encoding="ascii"))["clients"]

    def reject(self,reason):
        with self.assertRaisesRegex(ValueError,reason):
            r.events(self.rows,self.clients,0)

    def test_duplicate(self):
        i=next(i for i,line in enumerate(self.rows) if line.startswith("LIVE reply inspect="))
        self.rows.insert(i,self.rows[i])
        self.reject("unexpected query")

    def test_reordered(self):
        inbox=self.clients["east"]["replies"]
        first,second,_=[i for i,x in enumerate(inbox) if x.startswith("inspect=")]
        inbox[first],inbox[second]=inbox[second],inbox[first]
        self.reject("wrong client")

    def test_revision(self):
        for lines in (self.rows,self.clients["east"]["replies"]):
            i=next(i for i,line in enumerate(lines) if " rev=3 " in line)
            lines[i]=lines[i].replace(" rev=3 "," rev=2 ")
        self.reject("diagnostic identity")

    def test_wrong_observation(self):
        for lines in (self.rows,self.clients["west"]["replies"]):
            i=next(i for i,line in enumerate(lines) if " rev=1 " in line)
            lines[i]=lines[i].replace(" in=-1 "," in=0 ")
        self.reject("input and output")

    def test_missing_signal(self):
        self.rows=[x for x in self.rows if not re.fullmatch(r"LIVE signal=\d+,4,1",x)]
        self.reject("east comparator")

    def test_missing_transfer(self):
        i=next(i for i,x in enumerate(self.rows) if re.fullmatch(r"LIVE dispatch=\d+,4,0,4,7,0,1,1,1,0,1,.*",x))
        del self.rows[i]
        self.reject("missing dispatch")

    def test_changed_intermediate_inventory(self):
        i=next(i for i,x in enumerate(self.rows) if re.fullmatch(r"LIVE dispatch=\d+,4,0,4,7,0,1,1,1,0,1,.*",x))
        self.rows[i]=self.rows[i][:-1]+"0"
        self.reject("intermediate stock")

    def test_duplicated_retained_item(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)
            for f in BASE.glob("cold*"): shutil.copyfile(f,path/f.name)
            shutil.copyfile(BASE/"visit-east.nbt",path/"cold-east.nbt")
            with self.assertRaisesRegex(ValueError,"retained product"):
                r.disk(path,1)


if __name__=="__main__":
    unittest.main()
