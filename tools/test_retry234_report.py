import tempfile,unittest
from pathlib import Path
import retry234_report as r


class Wait(unittest.TestCase):
    def test_archive(self):
        root=r.d.EXP
        with tempfile.TemporaryDirectory() as tmp:
            r.report(root,Path(tmp))
            for p in Path(tmp).glob("*.csv"):
                self.assertEqual(p.read_bytes(),(root/p.name).read_bytes(),p.name)

    def test_observation_loss(self):
        path=r.d.EXP/"runs"
        result,stats=r.one(path,"0RM")
        cover=result[-1]
        idx=max(range(768),key=lambda k:stats[k]["generation"]+stats[k]["sync"])
        for k in ("initial","normal","eligible","gen_done","peak","distinct"):
            entry=stats[idx].copy()
            if k in ("initial","normal","gen_done"): entry[k]+=1
            elif k=="eligible": entry["removed"]=entry[k]+1
            else: entry[k]=0
            bad=[*stats]; bad[idx]=entry
            with self.subTest(field=k), self.assertRaises(ValueError): r.validate(bad,cover)
        with self.assertRaises(ValueError): r.validate(stats[:768],cover)


if __name__=="__main__":
    unittest.main()
