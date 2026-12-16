import csv
import random
import tempfile
import unittest
from pathlib import Path

import duet_report as m
from duet_report import MS
import region_fixture as fixture


class DuetTests(unittest.TestCase):
    def test_fixture_and_reject_corruption(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            result=fixture.prepare(tmp=root)
            self.assertEqual(result["payload"],3523801)
            self.assertEqual(result["headers"],480*8192)
            before=(root/"before").read_bytes()
            after=(root/"after").read_bytes()
            rows,coords=fixture.trace()
            rows[0]["full"]="0"*64
            with self.assertRaisesRegex(ValueError,"host payload"):
                fixture.build(before,after,rows,coords)
            rows,_=fixture.trace()
            p=fixture.slot(*coords[0])
            after=after[:p]+before[p:p+4]+after[p+4:]
            with self.assertRaisesRegex(ValueError,"live sector"):
                fixture.build(before,after,rows,coords)

    def test_region_clock_and_identity(self):
        base=m.run.EXP/"runs/0"
        info=next(w for w in m.read(base,"windows") if w["arm"]>=2)
        chunk=[r for r in m.read(base,"region") if r["window"]==info["window"]]
        plan=[(r["slot"],r["at"],r["bytes"]) for r in chunk]
        m.check_region(chunk,plan,info["anchor"])
        for bad in [dict(index=2),dict(at=0),dict(begin=info["anchor"]-1),
                    dict(data=chunk[0]["end"]+1)]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                m.check_region([{**chunk[0],**bad},*chunk[1:]],plan,info["anchor"])

    def test_queue_and_counterfactual(self):
        # First batch takes 80 ms. Next starts late but finishes exactly on the deadline.
        spans=[(2*i*MS,2*MS) for i in range(40)]+[(80*MS+i*MS//2,MS//2) for i in range(40)]
        region=[dict(begin=a,data=a+n//2,end=a+n) for a,n in spans]
        def costs(i,start,stop):
            return m.costs(dict(index=i,due=i*50*MS,begin=start*MS,end=stop*MS),
                region,[r["end"] for r in region],dict(tick=i,cpu=0,alloc=0))
        first=costs(0,4,90)
        self.assertEqual((first["prior"],first["unfinished"],first["region_late"]),(0,15,1))
        self.assertEqual(first["overlap"],86*MS)
        self.assertEqual(first["saved_if_free"],10*MS)
        second=costs(1,120,130)
        self.assertEqual((second["prior"],second["unfinished"],second["region_late"]),(15,0,0))
        self.assertEqual(second["region_lag"],30*MS)
        self.assertEqual(second["excess"],30*MS)
        self.assertEqual(second["saved_if_free"],10*MS)
        self.assertEqual(costs(1,90,96)["saved_if_free"],0)

    def test_stage_attribution(self):
        parts=[(i,i+1) for i in range(79)]+[(79,95)]
        def probe(a,b):
            return m.longest("test",0,0,0,2,a,b,parts,[(-1,0)])
        self.assertEqual(probe(-5,0)["prior_overlap"],1)
        self.assertEqual(probe(-5,0)["any_overlap"],0)
        self.assertEqual(probe(0,79)["overlap"],0)
        self.assertEqual(probe(79,95)["contained"],1)
        self.assertEqual(probe(79,95)["prior_overlap"],0)
        self.assertEqual(probe(80,81)["overlap_share"],1)
        self.assertEqual(probe(80,81)["contained"],0)

    def test_paired_windows(self):
        with (m.run.EXP/"trials.csv").open() as src:
            rows=[{k:int(v) if v else None for k,v in row.items()} for row in csv.DictReader(src)]
        random.Random(33).shuffle(rows)
        pairs=list(m.pair(rows))
        self.assertEqual(len(pairs),768)
        self.assertEqual(sum(p["busy"] and p["wall"]<0 for p in pairs),305)
        with self.assertRaisesRegex(ValueError,"unmatched"):
            list(m.pair(rows[1:]))
        busy=[t for t in rows if t["arm"]>=2]
        for t in busy:
            self.assertEqual(t["finish"],max(t["lag"]+t["wall"],t["region_lag"]+t["service"]))
            self.assertEqual(t["saved_if_free"],t["finish"]-max(t["lag"],t["region_response"]))
            self.assertEqual(t["span"],t["finish"]-min(t["lag"],t["region_lag"]))
        effect=next(r for r in m.effects(pairs) if r["busy"] and r["metric"]=="finish")
        self.assertLess(effect["drop_low"],0)
        self.assertGreater(effect["drop_high"],0)

    def test_offline_host_has_earlier_batch(self):
        rows=list(m.host_stages())
        self.assertEqual(len(rows),192)
        late=[r for r in rows if r["slow"] and r["first_region"]>=r["first"]]
        self.assertEqual(len(late),23)
        self.assertTrue(all(r["prior_overlap"] and not r["any_overlap"] for r in late))


if __name__=="__main__":
    unittest.main()
