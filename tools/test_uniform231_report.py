import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import uniform231_report as r


class Uniform(unittest.TestCase):
    def test_archive(self):
        root=r.d.EXP
        with tempfile.TemporaryDirectory() as tmp:
            r.report(root,Path(tmp))
            for p in Path(tmp).glob("*.csv"):
                self.assertEqual(p.read_bytes(),(root/p.name).read_bytes(),p.name)

    def test_unchecked_and_fallback(self):
        path=r.d.EXP/"runs"
        counts=r.read(path/"0VT-uniform231.csv.gz")
        for forged in ([{**counts[0],"checks":-1},*counts[1:]],
                       [{**v,"mixed":0} for v in counts],
                       [{**v,"checks":v["checks"]+1} for v in counts]):
            with patch.object(r,"read",return_value=forged),patch.object(r.r,"one",return_value=None):
                with self.assertRaises(ValueError): r.one(path,"0VT")

    def test_no_probe_and_full_window(self):
        rows=r.read(r.d.EXP/"runs/0LT-loop.csv.gz")
        with self.assertRaises(ValueError): list(r.windows(rows[1:]))
        totals={v["window"]:v for v in r.windows(rows)}
        for key in ("alloc","over","sum_us"):
            self.assertAlmostEqual(totals["all"][key],sum(totals[str(i)][key] for i in range(0,768,128)))
            self.assertAlmostEqual(totals["moves"][key],totals["all"][key]-totals["0"][key])
        self.assertFalse((r.d.EXP/"runs/0LT-cover.csv.gz").exists())


if __name__=="__main__":
    unittest.main()
