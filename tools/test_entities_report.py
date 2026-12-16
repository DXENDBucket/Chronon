from collections import Counter
import gzip
from pathlib import Path
import tempfile
import unittest

import entities_report as r
from entity_nbt import decode,number,take

ROOT=r.host.EXP


class EntityTests(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"tables"
            r.report(ROOT,out)
            expected={p.name:p.read_bytes() for p in ROOT.iterdir() if p.suffix in {".csv",".html"}}
            self.assertEqual(len(expected),6)
            self.assertEqual(expected,{p.name:p.read_bytes() for p in out.iterdir()})

    def test_inputs(self):
        for f in range(6):
            self.assertEqual(sorted(r.PLANS[f//2]),list("012345"))
            for m in range(6):
                for row in range(1,13):
                    before=r.versions(f,m,row-1)
                    after=r.versions(f,m,row)
                    self.assertEqual(sum(x!=y for x,y in zip(before,after)),(0,1,20)[m%3])

    def test_equal_length_counterexample(self):
        base=ROOT/"runs/0"
        frames=[]
        with gzip.open(base/"records.gz") as stream:
            for w in r.read(base/"writes.csv"):
                raw=take(stream,number(stream))
                frame=take(stream,w["size"])
                take(stream,8192)
                if w["slot"]==6 and w["tick"] in (197,198):
                    self.assertEqual(len(frame),671)
                    self.assertEqual(decode(frame),raw)
                    frames.append(frame)
        a,b=frames
        self.assertNotEqual(a,b)
        self.assertEqual(decode(a).replace(b"chronon41-101",b"chronon41-102"),decode(b))
        with self.assertRaises(ValueError):
            r.verify_names(decode(b),12*32+27,1)
        with self.assertRaises(ValueError):
            r.permutations(decode(a),decode(b))
        with self.assertRaises(ValueError):
            decode(a[:-1])

    def test_corrupt_offset_and_header(self):
        i=7
        header=bytearray(8192)
        header[i*4:i*4+4]=bytes([0,0,2,1])
        w=dict(offset=8192,size=671)
        r.audit_header(header,bytes(8192),i,w)
        with self.assertRaises(ValueError):
            r.audit_header(header,None,i,{**w,"offset":12288})
        header[8100]=1
        with self.assertRaises(ValueError):
            r.audit_header(header,bytes(8192),i,w)

    def test_cannot_drop_late_or_partial_write(self):
        base=ROOT/"runs/0"
        s=r.read(base/"ticks.csv")[12]
        w=r.read(base/"writes.csv")[0]
        r.audit_write(s,w)
        for wrong in (dict(done=s["saved"]+1),dict(head0=w["data0"]-1),dict(size=0)):
            with self.assertRaises(ValueError):
                r.audit_write(s,{**w,**wrong})

    def test_confirmed_comparison(self):
        ts,events,_=r.load(ROOT/"runs",0)
        unchanged=[e for e in events if e["mode"]==3]
        self.assertEqual(Counter(e["raw_equal"] for e in unchanged),{1:240})
        for s in ts:
            s["last"]=s["end"]
        unchanged[0]["confirmed"]=0
        totals=r.summarize(unchanged,[s for s in ts if s["mode"]==3 and 1<=s["row"]<=12])
        self.assertEqual(totals["confirmed_equal"],239)
