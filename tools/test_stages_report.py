import csv
from pathlib import Path
import tempfile
import unittest

import stages_report as r


class StageTests(unittest.TestCase):
    def test_new_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"new"/"report"
            r.report(r.host.EXP,dest)
            expected={p.name:p.read_bytes() for p in r.host.EXP.iterdir() if p.suffix in (".csv",".html")}
            self.assertEqual(len(expected),11)
            self.assertEqual({p.name:p.read_bytes() for p in dest.iterdir()},expected)

    def test_invalid_spans(self):
        folder=r.host.EXP/"runs/0"
        w=r.read(folder/"writes0.csv")[0]
        s=r.read(folder/"probe.csv")[0]
        ref=s["data_pos"],s["bytes"]
        parts=r.detail(w,s,ref)
        self.assertEqual(parts["deflate"],sum(s[k] for k in r.DEFLATE))
        self.assertEqual(parts["deflate"]+sum(parts[k] for k in r.STAGES),w["leave"]-w["enter"])
        for key,value in [("thread",0),("phase",1),("bytes",s["bytes"]-1),("calls",0),
                          ("head_begin",s["data_end"]-1),("head_pos",4096),("head_bytes",8191),
                          ("data_pos",ref[0]+4096),("data_bytes",w["zlib"]),("returned",w["leave"]+1),
                          ("opened_alloc",s["stream_alloc"]-1),("head_cpu",w["write_cpu"]+1),
                          ("finish_cpu",w["write_cpu"]+1),("in_tag",s["written"]-s["tag"]+1),
                          ("finish",w["file_start"]-s["written"]+1)]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    r.detail(w,{**s,key:value},ref)

    def test_pairs(self):
        rows=[dict(fork=i,phase=p,row=j,on=int(on),
                   **{k:100*i+10*p+j+int(on) for k in r.COMMON})
              for i,s in enumerate(r.ORDERS) for p,on in enumerate(s) for j in range(r.BATCHES)]
        pairs=list(r.changes("replay",rows))
        within=[p["work"] for p in pairs if p["pair"]=="process"]
        matched=[p["work"] for p in pairs if p["pair"]=="input"]
        self.assertEqual((len(within),len(matched)),(6,12))
        self.assertEqual(sum(within),6)
        self.assertEqual(sum(matched),12)
        self.assertEqual(set(matched),{-99,101})
        with self.assertRaises(ValueError):
            list(r.changes("replay",rows[:-1]+[rows[0]]))
        rows[0]["on"]=0
        with self.assertRaises(ValueError):
            list(r.changes("replay",rows))

    def test_every_bound_by_backward_scan(self):
        model=r.read(r.host.EXP/"model.csv")
        self.assertEqual(len(model),144)
        for (f,p),rows in r.groups(model,("fork","phase")):
            folder=r.host.EXP/"runs"/str(f)
            ws=r.read(folder/f"writes{p}.csv")
            ts=r.read(folder/f"ticks{p}.csv")
            ds=[s for s in r.read(folder/"probe.csv") if s["phase"]==p]
            self.assertEqual(len(ds),480)
            for j,row in enumerate(rows):
                stop=(j+1)*40
                self.assertEqual(row["response"],ws[stop-1]["leave"]-ts[j]["begin"])
                for k in ["no_region",*(f"cut{x}" for x in range(0,101,5))]:
                    cost=best=0
                    for i in range(stop-1,-1,-1):
                        w,s=ws[i],ds[i]
                        saving=(w["file_stop"]-w["file_start"] if k=="no_region" else
                                int(k[3:])*(s["in_tag"]+s["in_tail"]+s["finish"])//100)
                        cost+=w["leave"]-w["enter"]-saving
                        best=max(best,w["request"]+cost)
                    self.assertEqual(row[k],best-ts[j]["begin"])

    def test_slow_call_peers(self):
        root=r.host.EXP
        with (root/"peers.csv").open() as stream:
            peers=list(csv.DictReader(stream))
        slow=set()
        for f in range(6):
            for s in r.read(root/f"runs/{f}/probe.csv"):
                for name in ("head","data"):
                    if s[name+"_end"]-s[name+"_begin"]>=10_000_000:
                        slow.add((str(f),str(s["phase"]),str(s["x"]),str(s["z"]),name))
        self.assertEqual({tuple(x[k] for k in ("fork","phase","x","z","call"))
                          for x in peers if x["slow"]=="1"},slow)
        for _,items in r.groups(peers,("phase","index","call")):
            self.assertEqual(len({x["fork"] for x in items}),3)
            self.assertEqual(len({x["full"] for x in items}),1)
            self.assertTrue(any(x["slow"]=="1" for x in items))
            for x in items:
                self.assertEqual(int(x["end"])-int(x["start"]),int(x["duration"]))
                self.assertLessEqual(int(x["level_overlap"]),int(x["duration"]))

    def test_replay_source_uses_same_method(self):
        code=r.replay.generate()
        definition=r.host.EXTRA[0].read_text(encoding="utf8")
        self.assertIn(definition[definition.index("    static final class Deflate"):
                                 definition.index("    public static DeflaterOutputStream")],code)
        self.assertIn("new Chunk(spans[i])",code)
        self.assertIn("new Chunk(null)",code)
        self.assertEqual({r.replay.plan(i)[8:] for i in range(6)},{"6666"})


if __name__=="__main__":
    unittest.main()
