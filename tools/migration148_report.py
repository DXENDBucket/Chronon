"""Replay exact and redirectable reads as one online problem per physical slot."""
import hashlib
import json
import re
from itertools import product

import overlay146_report as overlay
from cross61_report import cli,write


def step(state,request,m):
    """Unit read, or a mandatory publication. Return (new state, writes, redirects)."""
    a,counters=state
    x,force=request
    if force:
        return (x,{}),int(x!=a),0
    if a==x:
        return state,0,0
    counts=counters.copy()
    donor=min((v for v in counts if v!=x),default=None)
    if donor is not None:
        counts[donor]-=1
        if not counts[donor]:
            del counts[donor]
    counts[x]=counts.get(x,0)+1
    if counts[x]==2*m:
        return (x,{}),1,0
    return (a,counts),0,1


def potential(state,b,m):
    """Twice the potential so all checks are integral."""
    a,counts=state
    total=sum(counts.values())
    return 4*total if a==b else 6*m+total-3*counts.get(b,0)


def verify_bound(m):
    """By symmetry fix the online backing at 0. Also cover unreachable states."""
    values=range(4)
    moves=reads=barriers=states=0
    for triple in product(range(2*m+1),repeat=3):
        if sum(triple)>2*m or max(triple)==2*m:
            continue
        state=(0,{i:k for i,k in enumerate(triple,1) if k})
        states+=1
        for b in values:
            p=potential(state,b,m)
            require(p>=0,"negative potential")
            for x in values:
                require(potential(state,x,m)-p<=6*m*int(b!=x),"offline move")
                moves+=1
                for force in (False,True):
                    if force and x!=b:
                        continue  # Offline moved to x first.
                    after,w,r=step(state,(x,force),m)
                    a,count=after
                    require(a not in count and sum(count.values())<=2*m and
                            all(0<k<2*m for k in count.values()),"counter invariant")
                    require(2*(w*m+r)+potential(after,b,m)-p<=6*int(b!=x),"amortization")
                    reads+=int(not force)
                    barriers+=int(force)
    return dict(m=m,states=states,moves=moves,reads=reads,barriers=barriers)


def require(test,msg):
    if not test:
        raise ValueError(msg)


def frontier(requests):
    """No speculation needed. A useful write can wait until the first read it serves."""
    costs={(0,0):0}
    for x,force in requests:
        new={}
        for (a,w),r in costs.items():
            key=(x,w+int(a!=x))
            new[key]=min(r,new.get(key,r))
            if not force:
                cost=r+int(a!=x)
                new[a,w]=min(cost,new.get((a,w),cost))
        costs=new
    points={}
    for (_,w),r in costs.items():
        points[w]=min(r,points.get(w,r))
    best=None
    for w,r in sorted(points.items()):
        if best is None or r<best:
            yield w,r
            best=r


def online(requests,m):
    state=(0,{})
    w=r=0
    for event in requests:
        state,change,read=step(state,event,m)
        w+=change
        r+=read
    return w,r


def trace(lines):
    overlay.trace("Cwhole",lines)
    for line in lines:
        if line.startswith("SH tick="):
            t=int(line.split()[1].split("=")[1])
        if line.startswith("SH overlay="):
            label,n=overlay.read(line)
            i,old,x=map(int,label.split("=")[1].split("/"))
            yield dict(tick=t,group=i,kind="read",value=x,reads=n,backing=old)
        match=re.fullmatch(r"SH inspect=(\d)/(\d+)/\d+",line)
        end=re.fullmatch(r"SH op=(\d)/E\d+/\d+/\d+/(\d+)/\d+",line)
        if match or end:
            i,x=map(int,(match or end).groups())
            yield dict(tick=t,group=i,kind="inspect" if match else "end",value=x,reads=0,backing=x)


def requests(events):
    for e in events:
        if e["kind"]=="read":
            for _ in range(e["reads"]):
                yield e["value"],False
        else:
            yield e["value"],True


def prices(events,points,label):
    for m in (1,2,3,4,5,8,16,32):
        optimum=min(m*w+r for w,r in points)
        w,r=online(events,m)
        cost=m*w+r
        require(optimum<=cost<=3*optimum,"online cost")
        a=b=c=0
        for x,force in events:
            if force:
                b+=int(a!=x)
                a=x
            else:
                c+=int(a!=x)
        yield dict(series=label,m=m,opt=optimum,writes=w,redirects=r,cost=cost,
                   lazy_cost=m*b+c,ratio=round(cost/optimum,6) if optimum else "")


def report(root,out):
    path=root.parent/"146/runs/Cwhole.txt"
    manifest=json.loads((root/"input.json").read_text(encoding="utf8"))
    require(hashlib.sha256(path.read_bytes()).hexdigest()==manifest["Cwhole.txt"],"input")
    rows=list(trace(path.read_text(encoding="ascii").splitlines()))
    costs=[]
    points=[]
    for group in (0,1):
        seq=list(requests(e for e in rows if e["group"]==group))
        choices=list(frontier(seq))
        points.extend(dict(group=group,writes=w,redirects=r) for w,r in choices)
        costs.extend(prices(seq,choices,"group"+str(group)))
    bounds=[]
    attacks=[]
    for m in (1,2,3,4,5,8,16,32):
        if m<=8:
            bounds.append(verify_bound(m))
        for size in (2*m-1,2*m,128*m):
            seq=[(1,False)]*size+[(1,True)]
            w,r=online(seq,m)
            require((w,r)==(1,2*m-1),"tight sequence")
            attacks.append(dict(m=m,reads=size,force=1,opt=m,online=w*m+r,
                                lazy=size+m,ratio=round((w*m+r)/m,6)))
    # Two reads followed by a mandatory return reveal a bad price assumption.
    miss=[]
    sample=[(1,False),(1,False),(0,True)]
    w,r=online(sample,1)
    for price in range(1,9):
        actual=w*price+r
        opt=min(price*a+b for a,b in frontier(sample))
        miss.append(dict(assumed=1,actual=price,online=actual,opt=opt,above_three=int(actual>3*opt)))
    write(dict(events=rows,frontier=points,costs=costs,bounds=bounds,attacks=attacks,miss=miss),out)


if __name__=="__main__":
    cli(report)
