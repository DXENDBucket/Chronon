"""Experiment 20. Independent checks for the workload, deadlines and recorded samples."""
from fractions import Fraction
from itertools import product
from pathlib import Path
import unittest

import capacity_report as c


class CapacityTest(unittest.TestCase):
    def test_pairs(self):
        all_positions=set()
        for f,order in enumerate(c.ORDERS):
            self.assertCountEqual(order,c.SIZES)
            series={n:list(c.targets(f,n)) for n in c.SIZES}
            for n,groups in series.items():
                self.assertEqual(len(groups),12)
                self.assertEqual(len(set.union(*groups)),12*abs(n))
                self.assertEqual(list(map(len,groups)),[n]*12 if n>0 else [40,8]*6)
            for i in range(0,12,2):
                pair={n:b[i]|b[i+1] for n,b in series.items()}
                self.assertEqual(pair[-24],pair[24])
                self.assertTrue(pair[16]<pair[24]<pair[28]<pair[32]<pair[40])
                all_positions.update(pair[40])
        self.assertEqual(all_positions,set(product(range(192,224),range(200,216))))

    def test_deadline_matches_forward_simulation(self):
        # Include late clusters where the total work fits but its last suffix does not.
        fractions=[Fraction(i,4) for i in range(5)]
        for arrivals in ((0,1,2),(0,6,7),(2,2,2)):
            for costs in product((1,2,4),repeat=3):
                for fixed in (0,1,3):
                    writes=[dict(request=t,enter=0,file_start=d,leave=d+fixed)
                            for t,d in zip(arrivals,costs)]
                    left,needed=c.deadline(writes,9)
                    for reduction in fractions:
                        end=0
                        for start,d in zip(arrivals,costs):
                            end=max(start,end)+fixed+d*(1-reduction)
                        if not reduction:
                            self.assertEqual(left,max(0,end-9))
                        self.assertEqual(float(reduction)>=needed,end<=9)
        self.assertEqual(c.deadline([dict(request=0,enter=0,file_start=0,leave=9)],8),(1,float("inf")))

    def test_transient_and_growth(self):
        samples=[dict(first_request=i*10,prior=i*5,prior_age=i*2) for i in range(12)]
        counts=[(i*10,1+i*5) for i in range(12)]
        self.assertEqual(c.growing(samples,counts,40),(40,16,31,1))
        self.assertFalse(c.growing(samples,sorted(counts+[(95,0)]),40)[-1])
        for field in ("prior","prior_age"):
            self.assertFalse(c.growing([{**s,field:5} for s in samples],counts,40)[-1])
        burst=[dict(s,prior=40*(i%2)) for i,s in enumerate(samples)]
        self.assertFalse(c.growing(burst,counts,-24)[-1])

    def test_recorded_burst(self):
        folder=Path(__file__).resolve().parents[1]/"experiments/20/runs/0"
        ticks=c.read(folder/"ticks2.csv")
        writes=c.read(folder/"writes2.csv")
        other=[r for r in c.read(folder/"other.csv") if 760<=r["tick"]<832]
        rows,batches,w=c.analyze(ticks,writes,other,0,2)
        self.assertEqual(sum(t["completed_since_previous"] for t in rows),288)
        self.assertEqual([b["width"] for b in batches],[40,8]*6)
        self.assertLessEqual(w["pair_forced"],w["pair_crossings"])
        self.assertEqual(rows[-1]["pending"],0)
        for record,key,bad in [(ticks[0],"size",24),(ticks[0],"submitted",24),(ticks[0],"blocked",1),
                               (ticks[0],"left",1),(writes[0],"x",0),(writes[0],"zlib",0),
                               (writes[0],"file_start",writes[0]["enter"]-1),
                               (writes[0],"file_stop",writes[0]["leave"]+1),
                               (writes[0],"done",ticks[-1]["finish"]+1)]:
            old=record[key]
            record[key]=bad
            with self.assertRaises(ValueError):
                c.validate(ticks,writes,other,0,2)
            record[key]=old


if __name__=="__main__":
    unittest.main()
