"""Count mixed groups in partitions of the real line order. No reordering is allowed."""
import math
import random
import load114_runs as host
from load114_runs import N,lab,check

EXP=lab.ROOT/"experiments/115"
WIDTHS=(8,32,128,512,1024,4096)
RATES=(0,1,15,30,60,120,240,512,1024,4096,8192,N//2)


def count(points,width,n=N):
    check(n%width==0 and len(set(points))==len(points) and all(0<=i<n for i in points),"positions")
    groups=[0]*(n//width)
    for i in points:
        groups[i//width]+=1
    return sum(0<t<width for t in groups)


def expected(n,width,k):
    denominator=math.comb(n,k)
    return n//width*((denominator-math.comb(n-width,k)-(math.comb(n-width,k-width) if k>=width else 0))/denominator)


def cases(k,width,n=N):
    groups=n//width
    yield "cluster",range(k)
    yield "stripes",[i%groups*width+i//groups for i in range(k)]
    yield "random",random.Random(611200+k).sample(range(n),k)
