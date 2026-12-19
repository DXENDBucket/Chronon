"""Independent, half-block coordinates only. Incremental model of stable #225 eligibility.
No world ticks, load tickets, RNG or callbacks. Per-player membership is kept for removal.
"""
from collections import Counter
from math import isqrt


def spans(at):
    """Inclusive x ranges at each row of each independent predicate, all in chunk units."""
    if at is None: return {}
    x,z=at
    px,pz=int(x*2),int(z*2)
    if px!=x*2 or pz!=z*2:
        raise ValueError("half-grid required")
    cx,cz=px//32,pz//32
    rows={}
    for predicate,r in ((0,9),(1,8),(3,6)):
        for j in range(cz-r,cz+r+1):
            rows[predicate,j]=(cx-r,cx+r)
    # In doubled block coordinates the strict radius test is <= 256^2-1.
    # Each center is 32*k+16. Use floor division even at negative positions.
    for j in range(cz-8,cz+9):
        budget=256**2-1-(32*j+16-pz)**2
        if budget>=0:
            reach=isqrt(budget)
            lo,hi=(px-reach-16+31)//32,(px+reach-16)//32
            if lo<=hi: rows[2,j]=(lo,hi)
    return rows


def minus(a,b):
    if a is None: return
    lo,hi=a
    if b is None:
        yield from range(lo,hi+1)
    else:
        yield from range(lo,min(hi+1,b[0]))
        yield from range(max(lo,b[1]+1),hi+1)


def observed(r):
    if not r[0]: return 0
    if not r[1]: return 1
    if not r[2]: return 3
    return 23 if r[3] else 7


class Index:
    """One move is observable before the next. Independent gates may have different witnesses."""
    def __init__(self):
        self.players={}
        self.counts={}
        self.masks={}

    def move(self,who,at):
        previous=self.players.get(who,{})
        update=spans(at)
        dirt=set()
        writes=Counter()
        for key in previous.keys()|update.keys():
            gate,z=key
            before,after=previous.get(key),update.get(key)
            if before==after: continue
            for src,dst,sign in ((before,after,-1),(after,before,1)):
                for x in minus(src,dst):
                    pos=(x,z)
                    if pos not in self.counts: self.counts[pos]=[0]*4
                    row=self.counts[pos]
                    row[gate]+=sign
                    if row[gate]<0: raise AssertionError("negative coverage")
                    if row[gate]==(1 if sign>0 else 0): dirt.add(pos)
                    writes[gate]+=1
        changes=sim=0
        for pos in dirt:
            row=self.counts[pos]
            before=self.masks.get(pos,0)
            after=observed(row)
            if after: self.masks[pos]=after
            else: self.masks.pop(pos,None)
            if not any(row): del self.counts[pos]
            changes+=before!=after
            sim+=bool((before^after)&16)
        if at is None: self.players.pop(who,None)
        else: self.players[who]=update
        return dict(outer=writes[0],near=writes[1],distance=writes[2],square=writes[3],
                    transitions=len(dirt),changed=changes,simulation=sim)

    def frame(self):
        result=bytearray(2048)
        for (x,z),v in self.masks.items():
            if not (-16<=x<48 and -16<=z<16): raise ValueError("outside recorder")
            result[x+16+64*(z+16)]=v
        return bytes(result)
