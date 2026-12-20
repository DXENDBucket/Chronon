import csv
from collections import defaultdict
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import steady232_report as r
from steady232_report import d


class Steady(unittest.TestCase):
    @unittest.skipUnless(d.base.q.build.base.MAPPINGS.is_file(),"local 1.21.1 mappings")
    def test_sources_without_jvm(self):
        # Reconstruct the patch against local mappings. No Java processes or server.
        with tempfile.TemporaryDirectory() as tmp, patch.object(subprocess,"Popen",side_effect=AssertionError):
            p=Path(tmp)
            files=d.instrument(d.base.q.build.compile_sources(p),p)
            src={f.name:f.read_text(encoding="utf8") for f in files}
            self.assertEqual(len(src),len(files))
            for name in ("Cover","Witness","Scan220","Subset223","Hot227"):
                self.assertNotIn(name+".java",src)
            self.assertIn("Near.premain(jvm);",src["Agent.java"])
            self.assertIn("Near.step(index);",src["Loop.java"])
            self.assertIn("Cursor232.step(index);",src["Loop.java"])
            self.assertNotIn("Cover.",src["Agent.java"]+src["Loop.java"])
            self.assertIn("Cursor232.ordinal=0;",src["Engine.java"])
            self.assertIn("p.u()!=x || p.v()!=y || p.w()!=z",src["MappedAccess.java"])
            self.assertIn("Cursor232.misses++;",src["MappedAccess.java"])

    def test_profiles(self):
        off=[*r.SETTINGS,"CABLE232 misses 0","CABLE232 near off"]
        live=[*r.SETTINGS,"CABLE232 misses 2","CABLE232 near live",
              *["NEAR class "+c+" live" for c in "aqb aqo aqs aqv aqw bsr".split()],"NEAR measured live"]
        self.assertEqual(r.profile("0BU",off),0)
        self.assertEqual(r.profile("1AU",live),2)
        for lines in (off,live[:-1],live[:-2]+live[-1:],live+["COVER site x"],
                      [s.replace("misses 2","misses -1") for s in live]):
            with self.assertRaises(ValueError):
                r.profile("1AU",lines)

    def test_components_and_schedule(self):
        # Feed both summary arms the very same #219 clocks. This is a zero-delta
        # test of pairing, partitions and accounting only. No new data are saved.
        samples={s:r.r.one(d.base.EXP/"runs","0"+s) for s in "UEOF"}
        tables=defaultdict(list)
        for j in d.JOBS:
            rows,loop,stock,requests,_=samples[j[-1]]
            self.assertTrue(all(t["chunks_ns"]<=v["host"] for v,t in zip(rows,loop,strict=True)))
            r.summarize(tables,j,(rows,loop,stock,requests,[]),0)
        r.pairs(tables)
        self.assertEqual(len(tables["pairs"]),72)
        self.assertEqual({v["mean_us"] for v in tables["pairs"]},{0})
        self.assertEqual({v["n"] for v in tables["pairs"] if v["scene"]=="steady"},{64,448,512})
        tables["components"][0]["chunks_us"]+=1
        with self.assertRaisesRegex(ValueError,"component sum"):
            r.pairs(tables)

    def test_aliases(self):
        results={(v["dx"],v["ways"],v["reset_each"]):v for v in r.counterexample()}
        self.assertEqual(len(results),8)
        self.assertEqual({v["hits"] for v in results.values() if v["reset_each"]},{0})
        self.assertEqual(results[32,1,0]["hits"],338*114)
        self.assertEqual(results[67,2,0]["hits"],338*114)
        self.assertEqual(results[67,1,0]["hits"],9658)
        self.assertLessEqual(results[67,1,0]["max_after"],169)

    def test_replay(self):
        root=d.EXP
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            r.report(root,out)
            self.assertEqual({f.name for f in root.glob("*.csv")},{f.name for f in out.glob("*.csv")})
            for f in out.glob("*.csv"):
                self.assertEqual(f.read_bytes(),(root/f.name).read_bytes(),f.name)
            with (out/"checks.csv").open(encoding="utf8") as stream:
                records=list(csv.DictReader(stream))
            self.assertEqual([v["job"] for v in records],d.JOBS)
            for v in records:
                self.assertEqual(int(v["physical"]),40960)
                self.assertEqual(int(v["new_coordinates"]),0)
                self.assertEqual(int(v["port_calls"]),1024*96)
                self.assertEqual(int(v["client_queries"]),24 if v["job"].endswith("O") else 0)


if __name__=="__main__":
    unittest.main()
