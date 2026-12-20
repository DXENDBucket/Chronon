"""Re-run exact distance, ordered short circuit and the independent spatial prediction."""
from collections import Counter,defaultdict
import csv
from functools import lru_cache
import gzip
import struct

import witness226_runs as d
import cover219_report as r
from cover219_report import check,cli,write

RECORD=struct.Struct(">Hhh6BI")
coordinate=lru_cache(None)(r.coordinate)


def events(path,j):
    with gzip.open(path/(j+"-events226.csv.gz"),"rt") as f:
        result=[dict(step=int(s),row=int(row),ns=int(t),kind=k,who=int(w),x=float(x),z=float(z),v=int(v))
                for s,row,t,k,w,x,z,v in list(csv.reader(f))[1:]]
    check(all(a["ns"]<=b["ns"] for a,b in zip(result,result[1:])),"main timeline")
    return result


def near(x,z,p):
    _,a,b,spec=p
    dx,dz=x*16+8-a,z*16+8-b
    return not spec and dx*dx+dz*dz<16384


def exact(p):
    x,z=int(p[1]//16),int(p[2]//16)
    return {(i,k) for i in range(x-8,x+9) for k in range(z-8,z+9) if near(i,k,p)}


def square(people,radius):
    return {(int(a//16)+x,int(b//16)+z) for _,a,b,_ in people
            for x in range(-radius,radius+1) for z in range(-radius,radius+1)}


class Distance:
    def __init__(self):
        self.people={}
        self.count=Counter()

    def move(self,roster):
        current={p[0]:p for p in roster}
        check(len(current)==len(roster),"duplicate")
        writes=0
        for k in self.people.keys()|current.keys():
            a,b=self.people.get(k),current.get(k)
            if a==b: continue
            old=exact(a) if a else set()
            new=exact(b) if b else set()
            writes+=len(old^new)
            for pos in old-new:
                self.count[pos]-=1
                if not self.count[pos]: del self.count[pos]
            self.count.update(new-old)
        self.people=current
        return writes


@lru_cache(None)
def ideal(roster,view,sim):
    # Explicitly test the settled-world rule even during transitions.
    players=[p for p in roster if not p[-1]]
    candidates=square(roster,view+1)
    allowed=square(roster,view)
    ball=set().union(*(exact(p) for p in players))
    active=ball&allowed
    return candidates,allowed,active,active&square(players,sim+1)


def replay(j,data,ev,cover,loop,profile=None):
    view,sim,points=profile or d.PATHS[j]
    bystep=defaultdict(list)
    for e in ev: bystep[e["step"]].append(e)
    check(len(bystep)==len(cover)==len(loop)==768,"steps")
    check(len(data)==RECORD.size*sum(q["ticking"] for q in cover),"length")
    check(ev[-1]["kind"]=="stop" and ev[-1]["row"]*RECORD.size==len(data),"closed")
    index=Distance()
    k=0
    first=ev[0]["v"]
    for step,(q,t) in enumerate(zip(cover,loop,strict=True),1):
        log=bystep[step]
        check(log[0]["kind"]=="start" and log[0]["v"]-first==t["start"] and log[0]["row"]==k,"anchor")
        roster=tuple((e["who"],e["x"],e["z"],e["v"]) for e in log if e["kind"]=="player")
        counts=Counter(e["kind"] for e in log)
        check(counts["filter"]==3 and counts["roster"]==1 and len(roster)==2,"roster")
        rep=next(e for e in log if e["kind"]=="roster")
        check(rep["v"]==step and rep["x"]==2 and rep["who"]==1,"revision")
        player=next(p for p in roster if p[1:3]!=(12.5,3.5))
        check(any(p[1:]==(12.5,3.5,0) for p in roster),"anchor player")
        writes=index.move(roster)
        ordered=footprint=checks=passed=coarse=miss=draws=blocks=fluids=omitted=0
        seen,asked,inhabited,actual=set(),set(),set(),set()
        for _ in range(q["ticking"]):
            i,x,z,m,n,draw,b,f,phase,rev=RECORD.unpack_from(data,RECORD.size*k)
            pos=x,z
            check(i==step and phase==1 and pos not in seen,"order")
            check(m in (0,1,3,15,111),"decision flags")
            seen.add(pos)
            key=coordinate(x,z)
            footprint+=key
            ordered=(ordered*0x100000001b3+key)&r.MASK
            if m&1:
                check(rev==step,"membership generation")
                asked.add(pos)
                match=pos in index.count
                if m&2:
                    passed+=1
                    first_hit=next((ix for ix,p in enumerate(roster,1) if near(x,z,p)),0)
                    check(bool(first_hit)==match==bool(m&4) and n==(first_hit or len(roster)),"predicate")
                else:
                    coarse+=1
                    miss+=match
                    check(n==0,"short circuit")
                if match and m&2: inhabited.add(pos)
                if m&64:
                    actual.add(pos)
                    omitted+=not any(near(x,z,p) and max(abs(x-p[1]//16),abs(z-p[2]//16))<=sim+1 for p in roster)
            else: check(n==0,"early exit")
            check(not (draw or b or f) or m&64,"effect")
            checks+=n; draws+=draw; blocks+=b; fluids+=f
            k+=1
        check((len(asked),len(inhabited),len(actual),draws,blocks,fluids)==tuple(
            q[c] for c in ("near","inhabited","simulated","draws","block","fluid")) and not q["spawned"],"effects")
        check(ordered==q["order"]&r.MASK and footprint&r.MASK==q["footprint"]&r.MASK,"fingerprints")
        expected=ideal(roster,view,sim)
        diffs=[len(a^b) for a,b in zip((seen,asked,inhabited,actual),expected)]
        yield dict(job=j,step=step,x=player[1],z=player[2],spectator=player[3],candidate=len(seen),
            asked=len(asked),graph_pass=passed,graph_reject=coarse,miss_without_graph=miss,tests=checks,
            writes=writes,inhabited=len(inhabited),simulated=len(actual),draws=draws,block=blocks,fluid=fluids,
            witness=int((6,6) in actual),edge=int((-16,0) in inhabited),miss_per_player=omitted,
            west=sum((-7,z) in actual for z in range(-3,4)),forced=int((-7,0) in actual),
            candidate_delta=diffs[0],asked_delta=diffs[1],inhabited_delta=diffs[2],simulated_delta=diffs[3],
            source=counts["source"],graph=counts["graph"],promote=counts["promote"],demote=counts["demote"],
            ready=counts["ready"],sendable=counts["sendable"])


def moves(j,path,ev,rows,profile=None):
    with (path/(j+"-issued.csv")).open() as f: issues=list(csv.DictReader(f))
    check([int(i["gate"]) for i in issues]==[128*i for i in range(1,6)],"schedule")
    positions=[e for e in ev if e["kind"]=="position"]
    for i,item in enumerate(issues,1):
        a,b=int(item["command"]),int(item["barrier"])
        x,z=(profile or d.PATHS[j])[2][i]
        writer=next(e for e in positions if (e["x"],e["z"])==(x,z) and a<=e["ns"]<=b)
        gate=128*i
        read=next(e for e in ev if e["ns"]>=writer["ns"] and e["kind"]=="player" and
                  e["who"]==writer["who"] and (e["x"],e["z"])==(x,z))
        check(gate<writer["step"]<=read["step"]<=gate+128,"clock domain")
        sample=rows[gate:gate+128]
        report=dict(job=j,signal=gate,x=x,z=z,write=writer["step"],read=read["step"],
            issue_write_us=(writer["ns"]-a)/1e3,write_read_us=(read["ns"]-writer["ns"])/1e3,
            last_diff=max((s["step"] for s in sample if any(s[k] for k in (
                "candidate_delta","asked_delta","inhabited_delta","simulated_delta"))),default=0))
        for key in ("source","graph","promote","demote","ready","sendable"):
            pairs=[s["step"] for s in sample if s[key]]
            report[key]=sum(s[key] for s in sample)
            report[key+"_first"]=min(pairs,default=0)
            report[key+"_last"]=max(pairs,default=0)
        yield report


def one(path,j,profile=None):
    v,s,points=profile or d.PATHS[j]
    check((path/(j+"-profile.txt")).read_text().splitlines()==[f"simulation-distance={s}",f"view-distance={v}"],"distances")
    result=r.one(path,j,second_positions=points[int(j=="1T"):])
    ev=events(path,j)
    data=gzip.decompress((path/(j+"-points226.bin.gz")).read_bytes())
    sites=(path/(j+"-witness.txt")).read_text().splitlines()
    check(sorted(x for x in sites if x.startswith("WITNESS"))==
          sorted(["WITNESS class "+name for name in ("aqb","aqk","aqs","aqv","bsr","apz")]+
                 ["WITNESS measured "+str(len(data)//RECORD.size)]),"sites")
    rows=list(replay(j,data,ev,result[-1],result[1],profile))
    return result,rows,list(moves(j,path,ev,rows,profile))


def report(root,out):
    path=root/"runs"
    tables=defaultdict(list)
    files=r.names(d.JOBS)+[j+s for j in d.JOBS for s in
        ("-profile.txt","-points226.bin.gz","-events226.csv.gz","-issued.csv","-witness.txt")]
    r.metadata(path,files,d.JOBS,d.sources())
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:
        result,rows,stages=one(path,j)
        r.summarize(tables,j,result,default_space=False)
        tables["trace"].extend(rows)
        tables["moves"].extend(stages)
        tables["summary"].append(dict(job=j,frames=len(rows),
             **{k:sum(x[k] for x in rows) for k in rows[0] if k not in ("job","step","x","z")},
             mismatch_steps=sum(any(x[k] for k in x if k.endswith("_delta")) for x in rows)))
    r.write(tables,out)


if __name__=="__main__":
    cli(report)
