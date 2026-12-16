import csv
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import attachment46_report as r


EXP=r.host.EXP
FOLDER=EXP/"runs/capture-0"


class AttachmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ticks=r.phase.clock(FOLDER,0,"capture")
        cls.records=r.table(FOLDER/"events.csv")
        cls.jobs=r.journal(cls.records,cls.ticks)
        cls.raw=r.table(FOLDER/"attachments.csv")

    def test_wrong_version_same_size(self):
        i=next(i for i,row in enumerate(self.raw) if (row["tick"],row["dim"])==("103","0"))
        row=self.raw[i]
        prior=self.raw[int(row["prev"])]
        self.assertEqual(row["size"],prior["size"])
        for changes,reason in [
                (dict(encoded=prior["encoded"],value=prior["value"],same="1"),"attachment NBT"),
                (dict(same="1"),"byte comparison"),(dict(prev="-1"),"previous id"),
                (dict(started="0"),"worker FIFO"),(dict(size="48"),"JFR length")]:
            bad=self.raw.copy()
            bad[i]={**row,**changes}
            with self.subTest(changes=changes),self.assertRaisesRegex(ValueError,reason):
                r.decode_trace(bad,self.ticks,self.jobs,0)
        with self.assertRaisesRegex(ValueError,"inflight flag"):
            r.decode_trace([dict(self.raw[0],pending="1"),*self.raw[1:]],self.ticks,self.jobs,0)

    def test_file_events(self):
        i=next(i for i,row in enumerate(self.records)
               if row["target"]=="attach1" and row["event"]==r.phase.FORCE)
        for edit in [dict(target="attach0"),dict(start="1"),dict(bytes="48")]:
            bad=self.records.copy()
            bad[i]={**bad[i],**edit}
            with self.subTest(edit=edit),self.assertRaises(ValueError):
                r.journal(bad,self.ticks)

    def test_guard(self):
        guard=EXP/"runs/guard"
        cases=r.witnesses(guard)
        with tempfile.TemporaryDirectory() as d:
            copy=Path(d)/"guard"
            shutil.copytree(guard,copy)
            for scenario,field,value in [("readonly","error","none"),("external","same_file","true"),
                                         ("inflight","order","AAB"),("deleted","no_cleanup","1")]:
                with (copy/"cases.csv").open("w",newline="") as out:
                    w=csv.DictWriter(out,fieldnames=list(cases[0]))
                    w.writeheader()
                    for row in cases:
                        w.writerow({**row,field:value} if row["scenario"]==scenario and row["path"]=="host" else row)
                with self.subTest(scenario=scenario),self.assertRaises(ValueError):
                    r.witnesses(copy)

    def test_publication_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy=Path(tmp)/"capture"
            shutil.copytree(FOLDER,copy)
            path=copy/"level0.dat"
            data=bytearray(path.read_bytes())
            data[4]^=1  # Valid gzip with a different mtime. Decoded NBT alone cannot catch it.
            path.write_bytes(data)
            with self.assertRaisesRegex(ValueError,"last publication"):
                r.analyze(copy,0,"capture")

    def test_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            r.report(EXP,out)
            self.assertEqual(len(list(out.iterdir())),12)
            overall,=r.table(out/"overall.csv")
            self.assertEqual([int(overall[k]) for k in ("n","equal","length_false","pending","late")],
                             [1944,1728,216,0,258])
            self.assertEqual(len(r.table(out/"totals.csv")),6)
            for path in out.iterdir():
                self.assertEqual(path.read_bytes(),(EXP/path.name).read_bytes(),path.name)
            checks=r.table(out/"checks.csv")
            self.assertEqual(len(checks),6)
            self.assertTrue(all(c["forces"]=="726" and c["saves"]=="242" for c in checks))
            self.assertEqual(len(r.table(out/"pairs.csv")),54)
            tails=r.table(out/"tails.csv")
            peak=max(tails,key=lambda s:float(s["wall_ms"]))
            self.assertEqual((peak["observer"],peak["fork"],peak["tick"]),("control","0","482"))
            self.assertEqual(sum(int(x["entity_merged"]) for x in checks),4)
            for row in tails:
                self.assertAlmostEqual(float(row["union_ms"])+float(row["remaining_ms"]),float(row["span_ms"]))
            overlap=next(s for s in tails if s["tick"]=="454")
            self.assertGreater(float(overlap["fixture_write_ms"])+float(overlap["attach_force_ms"]),
                               float(overlap["span_ms"]))
            page=(out/"attachments.html").read_text(encoding="utf8")
            data=json.loads(page.split("const data=",1)[1].split(";")[0])
            self.assertEqual(len(data["cases"]),10)
            self.assertEqual(len(data["trace"]),1944)
            changed=[s for s in data["trace"] if not s["same"]]
            self.assertEqual(len(changed),216)
            self.assertTrue(all(s["same_size"] and s["dim"]=="overworld" and s["row"] in (3,6,9,12)
                                for s in changed))


if __name__=="__main__":
    unittest.main()
