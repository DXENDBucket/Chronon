import tempfile,unittest
from pathlib import Path
import pace233_report as r


class Ramp(unittest.TestCase):
    def test_archive(self):
        root=r.d.EXP
        with tempfile.TemporaryDirectory() as tmp:
            r.report(root,Path(tmp))
            for p in Path(tmp).glob("*.csv"):
                self.assertEqual(p.read_bytes(),(root/p.name).read_bytes(),p.name)

    def test_schedule(self):
        path=r.d.EXP/"runs"
        rows=r.read(path/"0RM-pace233.csv.gz")
        targets=r.validate(rows,8)
        self.assertEqual((len(targets),len(set(targets))),(248,8))
        for k,v in (("ns",0),("x",10),("step",130)):
            data=[*rows]
            data[128]={**data[128],k:v}
            with self.assertRaises(ValueError): r.validate(data,8)
        with self.assertRaises(ValueError): r.validate(rows,2)
        with self.assertRaises(ValueError): r.validate(rows[1:],8)


if __name__=="__main__":
    unittest.main()
