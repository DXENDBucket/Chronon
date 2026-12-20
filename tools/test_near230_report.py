from pathlib import Path
import csv
import tempfile
import unittest
from unittest.mock import patch
import near230_report as r


class Near(unittest.TestCase):
    def test_archive_and_interventions(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)
            r.report(r.d.EXP,dest)
            for p in dest.glob("*.csv"):
                self.assertEqual(p.read_bytes(),(r.d.EXP/p.name).read_bytes(),p.name)
            with (dest/"windows.csv").open() as f:
                data={(t["job"],int(t["window"])):t for t in csv.DictReader(f)}
            for j in ("2T","3T","4T"):
                for i in (3,4):
                    t=data[j,i]
                    self.assertEqual(float(t["spectator_tail"]),1)
                    self.assertEqual(int(t["patterns"]),1)
                    self.assertGreater(int(t["hits"]),0)
                    self.assertEqual(int(t["calls"]),int(t["comparisons"]))
            self.assertEqual(float(data["2T",3]["west_tail"]),7)
            self.assertEqual(float(data["3T",3]["west_tail"]),0)
            self.assertEqual(float(data["4T",3]["forced_tail"]),1)

    def test_tamper(self):
        path=r.d.EXP/"runs"
        records=r.read(path/"0T-near230.csv.gz")
        for k,v in (("hits",1000000),("comparisons",0),("rejected",1),("step",5)):
            forged=[{**records[0],k:v},*records[1:]]
            with self.subTest(k=k),patch.object(r,"read",return_value=forged),patch.object(
                    r.prev,"one",return_value=(None,[dict(step=1,graph_pass=records[0]["calls"])],None)):
                with self.assertRaisesRegex(ValueError,"comparison"):
                    r.one(path,"0T")


if __name__=="__main__":
    unittest.main()
