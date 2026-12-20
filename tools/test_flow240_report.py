import csv
from itertools import product
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import flow240_report as q


ROOT=Path(__file__).resolve().parents[1]/"experiments"/"240"


class FlowTest(unittest.TestCase):
    def test_age_bound(self):
        # Three 2-unit intervals. Unknown time before the trace is entirely
        # outside unload. Both dispatch samples are from the last interval.
        windows=[(a,b) for b in range(4,7) for a in range(-2,b+1)]
        for mask in product((0,1),repeat=6):
            loop=[dict(span=2,unload_ns=sum(mask[i:i+2])) for i in (0,2,4)]
            spans=[(b-a,sum(mask[max(0,a):b])) for a,b in windows]
            for (a,u),(b,v) in product(spans,repeat=2):
                loop[-1].update(task_matched=2,task_delay=a+b,task_wait_max=max(a,b))
                bound=q.overlap(loop,2)
                self.assertLessEqual(bound["overlap_age_ns"],u+v)
                self.assertLessEqual(bound["overlap_count"],(u>0)+(v>0))
                self.assertLessEqual(bound["peak_overlap_ns"],max(u,v))

    def test_preceding_time(self):
        t=dict(span=5,unload_ns=5,task_matched=2,task_delay=20,task_wait_max=10)
        # Tasks may be dispatched just as the all-unload interval begins.
        self.assertEqual(q.overlap([t],0)["overlap_age_ns"],0)
        self.assertEqual(q.overlap([dict(span=10,unload_ns=0),t],1)["overlap_count"],0)
        self.assertEqual(q.overlap([dict(span=10,unload_ns=8),t],1)["overlap_age_ns"],16)
        with self.assertRaisesRegex(Exception,"age or duration"):
            q.overlap([dict(t,task_delay=21)],0)

    def test_not_every_zero_is_a_refusal(self):
        t=dict(chunks_n=3,unload_n=3,save_n=0)
        c=dict(holders=1,promoted=0,saveChecks=0)
        self.assertEqual(q.refused(t,c),1)
        for k,v in (("chunks_n",2),("unload_n",4),("save_n",1)):
            self.assertEqual(q.refused(dict(t,**{k:v}),c),0)
        for k,v in (("holders",0),("promoted",1),("saveChecks",1)):
            self.assertEqual(q.refused(t,dict(c,**{k:v})),0)

    def test_player_park(self):
        t=dict(player_ns=70,park_ns=80,idle=30,span=100)
        self.assertEqual(q.player_park(t),20)
        self.assertEqual(q.player_park(dict(t,player_ns=10)),0)

    def test_archive(self):
        with TemporaryDirectory() as temp:
            out=Path(temp)
            q.report(ROOT,out)
            self.assertEqual(sorted(p.name for p in out.glob("*.csv")),sorted(p.name for p in ROOT.glob("*.csv")))
            def rows(name):
                with (out/(name+".csv")).open() as f:
                    return list(csv.DictReader(f))
            for p in out.glob("*.csv"):
                self.assertEqual(p.read_bytes(),(ROOT/p.name).read_bytes(),p.name)
            last=[r for r in rows("dispatch") if r["stage"]=="5" and r["job"][1]=="R"]
            self.assertEqual([int(r["overlap_count"]) for r in last],[373,373,367,367,358])
            self.assertTrue(all(r["ticks_balanced"]==r["ticks_three_misses"]=="128" for r in last))
            self.assertEqual([int(r["refused_ticks_lb"]) for r in rows("service")
                              if r["stage"]=="5" and r["job"][1]=="R"],[128,97,97,97,127])
            peaks=[r for r in rows("witnesses") if r["reason"]=="player_park"]
            self.assertEqual(len(peaks),25)
            self.assertTrue(all(r["previous_target"] and r["job"][1]=="R" and
                                int(r["step"]) in range(146,227,16) for r in peaks))
            self.assertEqual(sum(r["failed"]=="0" for r in peaks),18)
            self.assertEqual(len(rows("crossing")),5)
            self.assertEqual([int(r["last_removed"]) for r in rows("recovery")
                              if r["source"]=="236"],[1019,773,1013])
            self.assertFalse(any(int(r["sustained"]) for r in rows("budget")))


if __name__=="__main__":
    unittest.main()
