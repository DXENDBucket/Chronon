from bisect import bisect_right
import csv
import itertools
from collections import Counter
from fractions import Fraction
import random
import unittest

import entry_report as m
import entry_stats as stats
from worker_timeline import Timeline


def sample(fork,phase,row,slow,probe="base",active=0):
    return dict(experiment=31,fork=fork,phase=phase,row=row,slow=slow,probe=probe,active=active)


class EntryTest(unittest.TestCase):
    def test_progress_bound_vs_all_gap_subsets(self):
        for bits in itertools.product((0,1),repeat=7):
            events=[i+1 for i,x in enumerate(bits) if x]
            marks=[10+t for t in events]
            bounds,inside=stats.progress(10,18,[18,*reversed(marks),*marks,10,9,21])
            self.assertEqual(inside,events)
            gaps=[b-a for a,b in zip([0,*events],[*events,8])]
            self.assertEqual(bounds["max_gap"],max(gaps))
            self.assertEqual(bounds["gap_offset"],sum(gaps[:gaps.index(max(gaps))]))
            for numerator,name in ((5,"min_half"),(9,"min_90")):
                best=min(n for n in range(1,len(gaps)+1) if any(
                    10*sum(chosen)>=8*numerator for chosen in itertools.combinations(gaps,n)))
                self.assertEqual(best,bounds[name])
        with self.assertRaises(ValueError):
            stats.progress(1,1,[])

    def test_timing_boundaries_and_duration_bias(self):
        ws=[dict(row=0,file_start=3,file_stop=7),dict(row=1,file_start=8,file_stop=13)]
        line=Timeline([(3,7,1),(8,13,1)],1)
        self.assertEqual(m.exposure(line,ws,1,2,1),(0,0,None,None))
        self.assertEqual(m.exposure(line,ws,1,6,1),(0,3,None,None))
        self.assertEqual(m.exposure(line,ws,3,4,1),(1,1,0,0))
        self.assertEqual(m.exposure(line,ws,7,9,1),(0,1,None,None))
        self.assertEqual(m.exposure(line,ws,9,11,1),(1,2,1,1))
        with self.assertRaises(ValueError):
            m.exposure(line,ws,8,9,0)
        self.assertEqual(m.prefix_max(ws,4,9),3)
        self.assertEqual(m.prefix_max(ws,7,8),0)
        ws[1]["file_stop"]=1000
        self.assertEqual(m.prefix_max(ws,9,12),3)

    def test_budget_ties_and_residual(self):
        n=m.BUDGET
        self.assertEqual(m.crossing(n-10,10,n),"within")
        self.assertEqual(m.crossing(n-10,10,n+1),"after")
        self.assertEqual(m.crossing(n,1,n+1),"during")
        self.assertEqual(m.crossing(n+1,1,n+2),"before")
        with self.assertRaises(ValueError):
            m.crossing(n,2,n+1)

    def test_joint_weights_and_support(self):
        # First stratum's difference +1 weighs 3/4; second's -1 weighs 1.
        rows=[sample(0,0,i,int(i==0),active=int(i==0)) for i in range(4)]
        rows.extend(sample(1,0,i,int(i<2),active=int(i>=2)) for i in range(4))
        rows.append(sample(0,0,4,1,probe="stream"))
        def effect(g):
            return next(stats.contrasts(g,stats.WITHIN,"active",["slow"]))
        d=effect(rows)
        self.assertEqual((d["mixed"],d["blocks"],d["off"],d["on"]),(2,3,5,3))
        self.assertAlmostEqual(d["difference"],-1/7)
        self.assertEqual((d["drop_low"],d["drop_high"]),(-1,1))
        random.Random(31).shuffle(rows)
        self.assertEqual(effect(rows),d)
        self.assertIsNone(effect([r for r in rows if r["active"]])["difference"])
        with self.assertRaises(ValueError):
            effect([sample(0,0,0,1,active=None)])

    def test_streak_does_not_bridge_windows(self):
        a=[sample(1,0,i,v) for i,v in enumerate([0,1,1])]
        b=[sample(1,1,i,v) for i,v in enumerate([1,1,1])]
        m.history(a)
        m.history(b)
        self.assertIsNone(b[0]["prev_slow"])
        self.assertEqual([r["streak"] for r in a+b],[0,1,2,1,2,3])
        self.assertEqual(stats.expected_edges([a,b],stats.WITHIN),Fraction(8,3))
        self.assertEqual(stats.expected_edges([a,b],stats.JVM),Fraction(8,3))
        self.assertEqual(stats.distribution([a,b]),{2:1,3:2})
        with self.assertRaises(ValueError):
            m.history(b[::-1])

    def test_histograms_against_all_binary_strings(self):
        for n in range(1,8):
            for layout in itertools.product((0,1),repeat=n):
                if layout[0]!=0:
                    continue
                cases={}
                for flags in itertools.product((0,1),repeat=n):
                    counts=tuple(sum(x for x,y in zip(flags,layout) if y==i) for i in sorted(set(layout)))
                    count=sum(a*b for a,b in zip(flags,flags[1:]))
                    cases.setdefault(counts,Counter())[count]+=1
                for counts,expected in cases.items():
                    self.assertEqual(dict(stats.edge_counts(layout,counts)),expected)
        self.assertEqual(stats.quantile({4:1,6:1},1,2),4)
        with self.assertRaises(ValueError):
            stats.edge_counts((0,0),(3,))

    def test_convolution_by_explicit_placements(self):
        a=[sample(0,0,i,y,p) for i,(p,y) in enumerate(zip("abba",[1,1,0,0]))]
        b=[sample(0,1,i,y) for i,y in enumerate([1,0,1,0])]
        hist=Counter()
        for x in itertools.product((0,1),repeat=4):
            if x[0]+x[3]!=1 or x[1]+x[2]!=1:
                continue
            for y in set(itertools.permutations([1,0,1,0])):
                hist[sum(sum(j*k for j,k in zip(z,z[1:])) for z in (x,y))]+=1
        self.assertEqual(stats.distribution([a,b]),hist)
        self.assertEqual(stats.expected_edges([a,b],stats.WITHIN),
                         Fraction(sum(k*v for k,v in hist.items()),sum(hist.values())))


class ArchiveTest(unittest.TestCase):
    def test_raw_clocks_and_pairwise_expansion(self):
        root=m.ROOT/"experiments"
        with (root/"31/ticks.csv").open(newline="") as f:
            index={(int(r["experiment"]),int(r["fork"]),int(r["tick"])):r for r in csv.DictReader(f)}
        self.assertEqual(len(index),2208)
        blocks={}
        for number in range(25,31):
            for i in range(6 if number==30 else 8):
                path=root/str(number)/"runs"/str(i)
                for p in range(4):
                    writes=m.read(path/f"writes{p}.csv")
                    begin=sorted(w["file_start"] for w in writes)
                    end=sorted(w["file_stop"] for w in writes)
                    for t in m.read(path/f"ticks{p}.csv")[:12]:
                        a,b=t["level_start"],t["level_stop"]
                        r=index.pop((number,i,t["tick"]))
                        live=bisect_right(begin,a)-bisect_right(end,a)
                        self.assertEqual(live,int(r["active"]))
                        self.assertEqual(int(r["compress"]),b-a)
                        self.assertEqual(int(r["prefix"]),a-t["begin"])
                        self.assertEqual(int(r["wall"]),t["finish"]-t["begin"])
                        shared=sum(max(0,min(v,b)-max(u,a)) for u,v in zip(begin,end))
                        self.assertEqual(int(r["level_overlap"]),shared)
                        events=sorted({v-a for v in [*begin,*end] if a<v<b})
                        self.assertEqual(list(map(int,r["markers"].split())),events)
                        self.assertEqual(max(y-x for x,y in zip([0,*events],[*events,b-a])),int(r["max_gap"]))
                        if r["first_active"]:
                            self.assertEqual(r["probe"],"stream")
                        blocks.setdefault((number,i,p,r["probe"]),[]).append((live,int(b-a>=10_000_000)))
        self.assertFalse(index)
        # Expand all active/inactive pairs instead of using group means.
        numer=denom=Fraction()
        for g in blocks.values():
            for a,x in g:
                for b,y in g:
                    if a and not b:
                        numer+=Fraction(x-y,len(g))
                        denom+=Fraction(1,len(g))
        with (root/"31/differences.csv").open(newline="") as f:
            main,=[r for r in csv.DictReader(f) if r["mode"]=="window" and r["by"]=="all" and r["outcome"]=="slow"]
        self.assertAlmostEqual(float(numer/denom),float(main["difference"]),places=8)


if __name__=="__main__":
    unittest.main()
