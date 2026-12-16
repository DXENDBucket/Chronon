import gzip
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from entity_nbt import compound
import phase45_report as r


EXP=r.host.EXP
PILOT=EXP/"pilot/phase-2"


class PhaseTests(unittest.TestCase):
    def test_initial_attachments(self):
        with zipfile.ZipFile(r.host.SNAP) as snapshot:
            names=[k for k in snapshot.namelist() if k.endswith("/neoforge_data_attachments.dat")]
            self.assertEqual(len(names),3)
            for name in names:
                data=snapshot.read(name)
                self.assertEqual(len(data),48)
                self.assertEqual(compound(gzip.decompress(data))[b"data"],(10,{}))

    def test_latin_positions(self):
        forks=[i for i,k in r.host.PLAN if k=="phase"]
        self.assertEqual(sorted(forks),[1,2,5])
        for m in range(6):
            orders=[[a for t,k,a,n in r.prev.old.schedule(f) if t>=100 and n==0 and k==m] for f in forks]
            for column in zip(*orders):
                self.assertEqual(set(column),{0,1,2})

    def test_merged(self):
        rows=r.read(PILOT/"ticks.csv")
        old,nxt=(next(s for s in rows if s["tick"]==t) for t in (101,102))
        r.queue(old,nxt,2)
        self.assertEqual(old["merged"],4)
        with self.assertRaisesRegex(ValueError,"unfinished"):
            r.prev.check_mask(old,2)
        for change in [dict(mode=5),dict(row=12),dict(done=0),dict(hit=1),dict(payload=r.prev.FULL)]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                r.queue({**old,**change},nxt,2)
        with self.assertRaisesRegex(ValueError,"no successor"):
            r.queue(old,dict(nxt,overlap=0),2)

    def test_time_overlap(self):
        self.assertEqual(r.overlap([(0,7),(2,12)],[(5,7),(6,20)]),7)
        self.assertEqual(r.overlap([(0,10)],[(10,20)]),0)
        event=r.Event(1,23,r.FORCE,"fixture","io",5,"RegionFile")
        self.assertEqual(list(r.select([event],[(1,4),(5,12),(23,34)])),[[event],[event],[]])

    def test_stack_and_fifo(self):
        records=r.table(PILOT/"events.csv")
        events=[r.event(e) for e in r.table(PILOT/"detail.csv")]
        counts,jobs=r.validate_detail(records,events)
        self.assertEqual(counts["end"+r.ATTACH],242)
        self.assertEqual([job[-1] for job in jobs],[48]*726)
        for change in [dict(caller="none"),dict(role="server"),dict(thread=99999)]:
            bad=events.copy()
            ix=bad.index(jobs[0][2])
            bad[ix]=bad[ix]._replace(**change)
            with self.subTest(change=change),self.assertRaises(ValueError):
                r.validate_detail(records,bad)
        jobs[0],jobs[1]=jobs[1],jobs[0]
        with self.assertRaisesRegex(ValueError,"attachment order"):
            r.attachments(events,jobs,{},r.read(PILOT/"ticks.csv"),2,"pilot")

    def test_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            out=Path(temp)
            r.report(EXP,out)
            self.assertEqual(len(list(out.iterdir())),13)
            for path in out.iterdir():
                self.assertEqual(path.read_bytes(),(EXP/path.name).read_bytes(),path.name)
            page=(out/"timeline.html").read_text(encoding="utf8")
            charts=json.loads(page.split("const rows=",1)[1].split(";")[0])
            self.assertEqual(len(charts),4*18*13)
            self.assertTrue(all(0<=a<=b<=round(s["span_ms"]*1000,1)+0.1
                                for s in charts for _,a,b in s["lanes"]))
            for name in ("pilot_phases.csv","phases.csv"):
                phases=r.table(out/name)
                for s in phases:
                    for suffix,total in (("_only_ms","span_ms"),("_gap_ms","remaining_ms")):
                        self.assertAlmostEqual(sum(float(x) for k,x in s.items() if k.endswith(suffix)),float(s[total]))
                    self.assertLessEqual(float(s["join_force_ms"]),float(s["join_only_ms"]))
            self.assertEqual([int(s["written_B"]) for s in r.table(out/"attachments.csv")],[48]*2160)
            rows={int(s["tick"]):s for s in r.table(out/"pilot_phases.csv")}
            self.assertEqual(sum(int(s["merged"]) for s in rows.values()),33)
            self.assertGreater(int(rows[175]["attach_n"]),3)
            self.assertEqual(float(rows[137]["join_only_ms"]),0)
            self.assertGreater(float(rows[137]["replace_gap_ms"]),420)
