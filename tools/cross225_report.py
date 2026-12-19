"""Compare quantifier order, including disagreements at individual positions."""
from collections import defaultdict
import gzip
import re

import cells224_report as prev
from cells224_report import check,write,cli,metadata,names,summarize,one,validated
import cross225_runs as d
from coverage225 import Index


def mask(second,shared):
    people=((12.5,3.5),second)
    cells=bytearray(2048)
    for index in range(len(cells)):
        x,z=index%64-16,index//64-16
        conditions=[]
        for a,b in people:
            r=max(abs(x-a//16),abs(z-b//16))
            conditions.append((r<=9,r<=8,(16*x+8-a)**2+(16*z+8-b)**2<128**2,r<=6))
        if shared:
            conditions=[tuple(map(any,zip(*conditions)))]
        for candidate,near,inside,simulation in conditions:
            if candidate: cells[index]|=1
            if candidate and near: cells[index]|=2
            if candidate and near and inside:
                cells[index]|=4
                if simulation: cells[index]|=16
    return bytes(cells)


LABEL={d.A:"A",d.B:"B"}
MODELS={k:(mask(p,True),mask(p,False)) for p,k in LABEL.items()}


def different(a,b):
    return 0 if a==b else sum(x!=y for x,y in zip(a,b,strict=True))


def positions(text,path):
    fmt=r"\[(-?[\d.]+)d, (-?[\d.]+)d, (-?[\d.]+)d\]"
    observed=[tuple(map(float,re.fullmatch(fmt,s).groups())) for s in text.splitlines()]
    check(observed==[(x,-60,z) for x,z in [path[0],*path,path[-1]]],"actual player positions")


def compare(job,frames,cover):
    path=d.PATHS[job]
    for i,(obs,actual) in enumerate(validated(frames,cover)):
        target=LABEL[path[i//128 if len(path)>1 else 0]]
        other="B" if target=="A" else "A"
        shared,separate=MODELS[target]
        difference=different(obs,shared)
        first=next((k for k,(x,y) in enumerate(zip(obs,shared)) if x!=y),None) if difference else None
        yield dict(job=job,step=i+1,window=i//128,target=target,shared=difference,
                   separate=different(obs,separate),other=different(obs,MODELS[other][0]),
                   other_separate=different(obs,MODELS[other][1]),
                   x="" if first is None else first%64-16,z="" if first is None else first//64-16,
                   observed="" if first is None else obs[first],predicted="" if first is None else shared[first],
                   **dict(zip(prev.FIELDS,actual)))


def report(root,out):
    path=root/"runs"
    files=names(d.JOBS)+[j+s for j in d.JOBS for s in
           ("-subset.txt","-subset223.csv.gz","-profile.txt","-cells.bin.gz","-pos.txt")]
    metadata(path,files,d.JOBS,d.sources())
    tables=defaultdict(list)
    tables["stock"].append(prev.prev.old.seed(path))
    for label,(joint,local) in MODELS.items():
        for k,(x,y) in enumerate(zip(joint,local,strict=True)):
            if x!=y:
                tables["witness"].append(dict(target=label,x=k%64-16,z=k//64-16,shared=x,separate=y))
    static={}
    for j,points in d.PATHS.items():
        check((path/(j+"-profile.txt")).read_text().splitlines()==[
            "difficulty=peaceful","simulation-distance=5","spawn-animals=false","spawn-monsters=false",
            "view-distance=8"],"profile")
        positions((path/(j+"-pos.txt")).read_text(),points)
        result,trace=one(path,j,second_positions=points)
        summarize(tables,j,result,default_space=False)
        data=gzip.decompress((path/(j+"-cells.bin.gz")).read_bytes())
        if len(points)==1: static[LABEL[points[0]]]=data[-2048:]
        diff=list(compare(j,data,result[-1]))
        tables["diff"].extend(diff)
        # Independent integer row-span implementation. Check against the frozen
        # geometry, then record the actual observations without assuming a deadline.
        runtime=Index()
        runtime.move(0,(12.5,3.5))
        for w in range(6):
            window=diff[w*128:(w+1)*128]
            target=points[w if len(points)>1 else 0]
            changes=runtime.move(1,target)
            frame=runtime.frame()
            check(frame==MODELS[LABEL[target]][0],"incremental model")
            same=sum(frame==data[k*2048:(k+1)*2048] for k in range(w*128,(w+1)*128))
            tables["delta"].append(dict(job=j,window=w,target=LABEL[target],**changes,matching=same))
            tables["windows"].append(dict(job=j,window=w,target=window[0]["target"],
                shared=sum(not v["shared"] for v in window),separate=sum(not v["separate"] for v in window),
                other=sum(not v["other"] for v in window),
                neither=sum(bool(v["shared"] and v["other"]) for v in window),
                last_mismatch=max((i for i,v in enumerate(window,1) if v["shared"]),default=0),
                tail_simulated=window[-1]["simulated"],tail_inhabited=window[-1]["inhabited"],
                updates=sum(t["updates"] for t in trace[w*128:(w+1)*128]),
                builds=sum(t["builds"] for t in trace[w*128:(w+1)*128])))
    for k,(a,b) in enumerate(zip(static["A"],static["B"],strict=True)):
        if a!=b:
            tables["moved"].append(dict(x=k%64-16,z=k//64-16,a=a,b=b,simulation=int(bool((a^b)&16))))
    write(tables,out)


if __name__=="__main__":
    cli(report)
