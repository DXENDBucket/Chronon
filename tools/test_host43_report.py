from collections import Counter
import gzip
import json
from pathlib import Path
import tempfile
import unittest

import host43_report as r

EXP=r.host.EXP


class Host43Tests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"tables"
            r.report(EXP,out)
            expected={p.name:p.read_bytes() for p in EXP.iterdir() if p.suffix in {".csv",".html"}}
            self.assertEqual(len(expected),9)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in out.iterdir()})

    def test_order(self):
        plans=[[(m,a) for t,m,a,i in r.schedule(f) if i==0 and t>=100] for f in range(6)]
        for m in range(6):
            arms=[tuple(a for k,a in plan if k==m) for plan in plans]
            self.assertEqual(len(set(arms)),6)
            self.assertTrue(all(Counter(block)=={0:2,1:2,2:2} for block in zip(*arms)))
        for j in range(6):
            self.assertEqual({plan[3*j][0] for plan in plans},set(range(6)))

    def test_archive_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            src,packed=Path(tmp)/"capture",Path(tmp)/"archive"
            (src/"0").mkdir(parents=True)
            (src/"0/records.gz").write_bytes(gzip.compress(b"fixture"))
            files=r.host.lab.manifest(src)
            (src/"manifest.json").write_text(json.dumps({"files":files}))
            r.archive.check(src,files)
            r.archive.pack(src,packed)
            r.archive.check(packed,files)
            with r.archive.binary(packed/"0","records") as stream:
                self.assertEqual(stream.read(),b"fixture")
            (packed/"0/records.xz").write_bytes(r.archive.lzma.compress(b"changed"))
            with self.assertRaisesRegex(ValueError,"archive digest"):
                r.archive.check(packed,files)

    def sample(self):
        folder=EXP/"runs/0"
        times=r.clock(0,r.read(folder/"ticks.csv"))
        events=r.read(folder/"writes.csv")
        old={}
        with r.archive.binary(folder,"records") as stream:
            for w in events:
                raw=r.take(stream,r.number(stream))
                frame=r.take(stream,w["size"])
                if w["action"]>=2 and w["tick"]>=100:
                    return w,times[w["tick"]],old[w["slot"]],raw,frame
                old[w["slot"]]=w,raw,frame
        self.fail("no hit")

    def test_hit_requires_confirmation(self):
        w,s,(prev,data,record),raw,frame=self.sample()
        self.assertEqual(r.validate(w,s,(prev,data,record),raw,frame),record)
        with self.assertRaisesRegex(ValueError,"unsafe hit"):
            r.validate(w,s,({**prev,"done":w["submit"]+1},data,record),raw,frame)
        for wrong in (dict(overlap=1),dict(location=w["location"]+256),dict(stamp=w["hi"]+1)):
            with self.assertRaises(ValueError):
                r.validate({**w,**wrong},s,(prev,data,record),raw,frame)
        with self.assertRaisesRegex(ValueError,"unsafe hit"):
            r.validate(w,s,(prev,data,record),raw[:-1]+bytes([raw[-1]^1]),frame)

    def test_header_obligation(self):
        w,s,prev,raw,frame=self.sample()
        skipped=dict(w,action=3,head0=0,head1=0,stamp=w["old_stamp"],lo=w["old_stamp"])
        r.validate(skipped,dict(s,arm=2),prev,raw,frame)
        with self.assertRaisesRegex(ValueError,"header decision"):
            r.validate(skipped,dict(s,arm=1),prev,raw,frame)
        new=w["old_stamp"]+1
        with self.assertRaisesRegex(ValueError,"header decision"):
            r.validate(dict(skipped,stamp=new,hi=new),dict(s,arm=2),prev,raw,frame)

    def test_queue_and_costs(self):
        ts,_=r.load(EXP/"runs",0)
        for s in ts:
            if s["part"]!="active" or s["mode"]<0:
                continue
            self.assertEqual(s["data"]+s["hits"],20)
            self.assertEqual(s["heads"]+s["skipped"],20)
            self.assertLessEqual(s["in_wait"],s["service"])
            if s["mode"]>=3:
                self.assertEqual((s["after"],s["qout"],s["forces"]),(0,0,1))
            if s["mode"]%3==2:
                self.assertEqual(s["hits"],0)

    def test_fail_closed(self):
        ts=r.read(EXP/"runs/0/ticks.csv")
        for key in ("forces","qout","wait_end"):
            copy=[t.copy() for t in ts]
            next(s for s in copy if s["row"]==0)[key]+=1
            with self.assertRaises(ValueError):
                r.clock(0,copy)

    def test_force_evidence(self):
        folder=EXP/"repeat/4"
        ts,_=r.load(EXP/"repeat",4)
        table=list(r.file_events(folder/"events.csv",ts))
        self.assertEqual(len(table),132)
        self.assertEqual(sum(row["part"]=="active" for row in table),108)
        s=next(s for s in ts if s["tick"]==176)
        s["bytes"]+=1
        with self.assertRaisesRegex(ValueError,"JFR vs channel"):
            list(r.file_events(folder/"events.csv",ts))
