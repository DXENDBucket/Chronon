import tempfile
import csv
import unittest
from pathlib import Path
from collections import defaultdict
import hot227_report as r

PATH=r.d.EXP/"runs"


class Hot(unittest.TestCase):
    def test_prior_prediction(self):
        data=list(r.prior())
        self.assertEqual(len(data),12)
        prior=[i for i in data if i["round"]==223]
        self.assertEqual([int(i["median_B"]) for i in prior],
                         [452664,452856,449752,454768,451740,450732])

    def test_subintervals(self):
        for job in ("0DU","0BT"):
            (rows,loop,stock,_,_),hot,scans=r.one(PATH,job)
            self.assertEqual(stock["physical"],40960)
            for k in ("arm","positions","miss","callback_n","engine_bytes","topology_ns",
                      "submit_n","poi_max_start","publish_n","cb_saved" if scans else "submit_ns"):
                with self.subTest(job=job,k=k):
                    prev=hot[136][k]
                    hot[136][k]=10**12
                    with self.assertRaises(ValueError):
                        r.verify_hot(rows,loop,hot,job=="0DU",scans)
                    hot[136][k]=prev

    def test_markers(self):
        (_,loop,_,_,_),hot,_=r.one(PATH,"0DU")
        loop[323]["start"]+=1
        with self.assertRaisesRegex(ValueError,"clock alignment"):
            list(r.timeline(PATH,"0DU",loop,hot,defaultdict(list)))

    def test_archived_contrast(self):
        def table(name):
            with (PATH.parent/(name+".csv")).open(encoding="utf8") as f:
                return list(csv.DictReader(f))
        control=[v for v in table("contrast") if v["phase"]=="steady"]
        self.assertEqual(len(control),32)
        self.assertEqual({(int(v["topology_B"]),int(v["miss"])) for v in control},{(18816*24,0)})
        natural=[v for v in table("original") if v["phase"]=="steady"]
        self.assertEqual(len(natural),64)
        self.assertEqual({int(v["topology_B"]) for v in natural},{18816*24-16})
        events=[v for v in table("stacks") if v["job"]=="0AU" and v["stage"]=="topology"]
        self.assertEqual(sum(int(v["samples"]) for v in events if v["object_B"]=="24" and
                            v["stack"].startswith("jd|MappedAccess.cable|")),42)
        old=next(v for v in table("bursts") if v["job"]=="0VT" and v["step"]=="520")
        self.assertEqual([int(old[k]) for k in ("queued","drained","checks","work_ns")],
                         [545,50,0,108273100])

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)
            r.report(PATH.parent,target)
            self.assertEqual({p.name for p in target.glob("*.csv")},{p.name for p in PATH.parent.glob("*.csv")})
            for f in target.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(PATH.parent/f.name).read_bytes(),f.name)


if __name__=="__main__":
    unittest.main()
