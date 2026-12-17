"""Decode both save domains independently and replay each callback against a scalar model."""
import gzip
import json
import re
import gates131_runs as d
from gates131_runs import check,lab,nbt
from vanilla127_report import integer,inventory,pack,old,write,cli


def disk(raw,step):
    root=nbt.compound(nbt.decode(raw))
    check(integer(root,b"xPos")==integer(root,b"zPos")==0,"chunk position")
    kind,(sub,entries)=root[b"block_entities"]
    check((kind,sub,len(entries))==(9,10,32),"fixture")
    lookup={(integer(t,b"x"),integer(t,b"y"),integer(t,b"z")):t for t in entries}
    made=0
    for i,(x,z) in enumerate(d.v.POINTS):
        done=step==16 or step==8 and i in (3,5,6,7)
        for y in (4,5,6,7):
            tag=lookup[x,y,z]
            block=b"minecraft:hopper" if y==6 else b"minecraft:barrel"
            check(tag[b"id"]==(8,block),"block type")
            cells=inventory(tag)
            want={}
            if i==4 and y==4:
                want[1]=("minecraft:stone",64)
            if y==4 and done:
                want[0]=("minecraft:stone",1)
            elif y==5 and not done:
                want[0]=("minecraft:cobblestone",1)
            check(cells==want,"slot or mass "+str((i,y,cells,want)))
        made+=int(done)
    return made


def command(raw):
    contents=nbt.compound(gzip.decompress(raw))[b"data"][1][b"contents"][1]
    check(set(contents)=={b"line",b"gate"},"storage keys")
    return tuple(integer(contents[k][1],b"phase",4) for k in (b"line",b"gate"))


def scalar():
    a=[1]*8
    b=[0]*8
    work=[0]*8
    for t in range(1,17):
        trace=[]
        def view(kind,i):
            trace.append(f"EV {kind}{i} "+" ".join(f"{v}/{x}/{y}" for v,x,y in zip(work,a,b)))
        made=cancel=0
        for i in range(8):
            if not a[i] or (t==7 and i==1):
                continue
            work[i]=min(8,work[i]+1)
            if work[i]!=8 or b[i]>=64:
                continue
            if i in (0,2,4,7):
                view("B",i)
                if t==8 and i==0:
                    a[1],work[1],a[7]=0,0,2
                    cancel=1
                    view("X",i)
                    continue
                if t==8 and i==2:
                    a[1],a[2],work[2]=1,0,0
                view("R",i)
            if not a[i]:
                continue
            a[i]-=1
            b[i]+=1
            made|=1<<i
            work[i]=0
            if i in (3,5,7):
                view("F",i)
                if t==8 and i==3:
                    a[2],a[7],b[4]=1,1,64
                if t==8 and i==5:
                    b[4]=0
                view("A",i)
        yield trace,(pack(work),cancel,made)


def verify(path,j):
    text=(path/(j+".txt")).read_text(encoding="ascii")
    hook=j not in ("seed","inspect")
    check(text.count("CHRONON tickHook=1")==text.count("CHRONON installed=2")==int(hook)
          and sorted(re.findall(r"CHRONON module=(\S+)",text))==(["control.Traffic","line.Press"] if hook else [])
          and "BARRIER_saved" in text,"two modules")
    end=0 if j=="seed" else 8 if j.endswith("cut") else 16
    seen=disk((path/(j+".bin")).read_bytes(),end)
    expected=list(scalar())
    if end:
        check(command((path/(j+".dat")).read_bytes())==(expected[end-1][1][0],1),"save boundary")
    if not hook:
        check("LINE " not in text and "EV " not in text and (end or "ALL_FED" in text),"pure vanilla")
        return dict(job=j,ticks=0,events=0,made=0,reads=0,probes=0,batches=0,disk=seen)
    start=8 if j.endswith("resume") else 0
    want=expected[start:end]
    state=expected[7][1][0] if start else 0
    check(re.findall(r"LINE armed=(\d+) latch=(\d+)",text)==[(str(state),str(int(bool(start))))],"load both")
    rows=[line for line in text.splitlines() if line.startswith(("EV ","LINE tick="))]
    cursor=reads=events=made=probes=batches=0
    for k,(trace,sig) in enumerate(want,1):
        check(rows[cursor:cursor+len(trace)]==trace,f"{j} step {k} callback observations")
        cursor+=len(trace)
        events+=len(trace)//2
        row=re.fullmatch(r"LINE tick=(\d+) time=(\d+) work=(\d+) canceled=(\d+) made=(\d+) reads=(\d+) probes=(\d+) batches=(\d+)",rows[cursor])
        check(row is not None,"row")
        step,time,w,c,m,r,p,n=map(int,row.groups())
        if k==1:
            base=time
        check(step==k and time==base+k-1 and (w,c,m)==sig,"step or result")
        check((n==0 and r>=16 if j[0]=="P" else 1<=n<=8 and r>=8),"policy")
        cursor+=1
        made+=m.bit_count()
        reads+=r
        probes+=p
        batches+=n
    check(cursor==len(rows) and seen==made+4*bool(start),"end")
    return dict(job=j,ticks=len(want),events=events,made=made,reads=reads,probes=probes,batches=batches,disk=seen)


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,[j+s for j in d.JOBS for s in (".bin",".txt")]+[j+".dat" for j in d.BASE])
    ref=json.loads((d.v.EXP/"runs/manifest.json").read_text())
    check(m["jobs"]==d.JOBS and m["base_world"]==d.BASE and m["sources"]==d.sources() and
          all(m[k]==ref[k] for k in ("properties","flags","libraries","bundle","mappings")) and
          set(m["modules"])=={"mod.jar","gate.jar"} and len(set(m["modules"].values()))==2,"environment")
    write(dict(summary=[verify(path,j) for j in d.JOBS]),out)


if __name__=="__main__":
    cli(report)
