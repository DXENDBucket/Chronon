"""Stratified differences and a finite reference distribution for adjacent slow calls."""
from collections import Counter,defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import combinations,product
from math import fsum

JVM=("experiment","fork")
WINDOW=(*JVM,"phase")
WITHIN=(*WINDOW,"probe")


def key(r,fields):
    return tuple(r[k] for k in fields)


def grouped(rows,fields):
    groups=defaultdict(list)
    for r in rows:
        groups[key(r,fields)].append(r)
    return groups


def contrasts(rows,fields,signal,outcomes):
    """Use a common weight for both states. Ignore strata without both states.

    The weight n0*n1/(n0+n1) is the within-stratum sum of squares of a
    binary signal. No model of random exposure or independent ticks assumed.
    """
    blocks=grouped(rows,fields)
    valid=[]
    for g in blocks.values():
        if any(r[signal] not in (0,1) for r in g):
            raise ValueError("invalid state")
        a=[r for r in g if not r[signal]]
        b=[r for r in g if r[signal]]
        if a and b:
            valid.append((a,b,len(a)*len(b)/len(g)))
    mass=fsum(w for _,_,w in valid)
    support=dict(samples=len(rows),blocks=len(blocks),mixed=len(valid),
                 off=sum(len(a) for a,_,_ in valid),on=sum(len(b) for _,b,_ in valid))
    for name in outcomes:
        stats=dict(signal=signal,outcome=name,**support)
        parts=[]
        for a,b,w in valid:
            x,y=(sum(r[name] for r in g)/len(g) for g in (a,b))
            parts.append((x,y,w,key(a[0],JVM)))
        left=right=delta=low=high=None
        if parts:
            left=fsum(x*w for x,y,w,j in parts)/mass
            right=fsum(y*w for x,y,w,j in parts)/mass
            delta=right-left
            # Only for nested strata. Removing a JVM must never leave one
            # member of a cross-process pair in the calculation.
            if set(JVM)<=set(fields):
                totals=defaultdict(float)
                weights=defaultdict(float)
                for x,y,w,j in parts:
                    totals[j]+=(y-x)*w
                    weights[j]+=w
                if len(totals)>1:
                    reduced=[(mass*delta-totals[j])/(mass-weights[j]) for j in totals]
                    low,high=min(reduced),max(reduced)
        yield dict(**stats,positive=sum(y>x for x,y,_,_ in parts),negative=sum(y<x for x,y,_,_ in parts),
                   **{k:None if v is None else round(v,9) for k,v in
                      zip(("mean_off","mean_on","difference","drop_low","drop_high"),(left,right,delta,low,high))})


def expected_edges(windows,fields):
    """Exchange labels within strata, keeping each window's edges fixed."""
    totals=Counter()
    counts=Counter()
    for g in windows:
        for r in g:
            k=key(r,fields)
            totals[k]+=r["slow"]
            counts[k]+=1
    result=Fraction()
    for g in windows:
        for a,b in zip(g,g[1:]):
            x,y=key(a,fields),key(b,fields)
            same=int(x==y)
            result+=Fraction(totals[x]*(totals[y]-same),counts[x]*(counts[y]-same))
    return result


@lru_cache(maxsize=256)
def edge_counts(labels,counts):
    """Enumerate distinct placements per observation type, including cross-type edges."""
    if not labels or len(labels)>12 or set(labels)!=set(range(len(counts))):
        raise ValueError("bad window")
    choices=[]
    for i,n in enumerate(counts):
        positions=[j for j,k in enumerate(labels) if k==i]
        if not 0<=n<=len(positions):
            raise ValueError("bad slow count")
        choices.append([sum(1<<j for j in group) for group in combinations(positions,n)])
    hist=Counter()
    for masks in product(*choices):
        mask=sum(masks)
        hist[(mask & (mask>>1)).bit_count()]+=1
    return tuple(sorted(hist.items()))


def distribution(windows):
    """Exact integer convolution, never connect adjacent windows."""
    hist={0:1}
    for g in windows:
        kinds=sorted({r["probe"] for r in g})
        labels=tuple(kinds.index(r["probe"]) for r in g)
        counts=tuple(sum(r["slow"] for r in g if r["probe"]==k) for k in kinds)
        new=Counter()
        for n,weight in edge_counts(labels,counts):
            for j,previous in hist.items():
                new[j+n]+=weight*previous
        hist=new
    return hist


def quantile(hist,numer,denom):
    total=sum(hist.values())
    seen=0
    for x,n in sorted(hist.items()):
        seen+=n
        if seen*denom>=numer*total:
            return x
    raise ValueError("empty distribution or invalid quantile")


def progress(start,stop,markers):
    """Bound continuous intervals without a timestamp, including both edge gaps.

    Each hypothesized stop that prevents *all* markers must fit into one gap.
    The union of k such stops is no longer than the k largest gaps combined.
    """
    if start>=stop:
        raise ValueError("empty observation")
    inside=sorted({t-start for t in markers if start<t<stop})
    points=[0,*inside,stop-start]
    gaps=sorted(((b-a,a) for a,b in zip(points,points[1:])),key=lambda pair:-pair[0])
    half=None
    total=0
    for n,(size,_) in enumerate(gaps,1):
        total+=size
        if half is None and 2*total>=stop-start:
            half=n
        if 10*total>=9*(stop-start):
            break
    return dict(events=len(inside),max_gap=gaps[0][0],gap_offset=gaps[0][1],min_half=half,min_90=n),inside
