"""Check actual region content, persistent phase and a scalar oracle for the loaded module."""
import gzip
import re

import vanilla127_runs as d
from vanilla127_runs import HOOK,ACTIVE,JOBS,check,lab,nbt
from cross61_report import old,cli,write
from line48_report import integer,inventory

SAVED={"cut","resume","whole","inspect"}


def phase(path):
    root=nbt.compound(gzip.decompress(path.read_bytes()))
    data=root[b"data"][1][b"contents"][1][b"line"][1]
    check(set(data)=={b"phase"},"storage namespace")
    return integer(data,b"phase",4)


def load(raw):
    root=nbt.compound(nbt.decode(raw))
    check(integer(root,b"xPos")==integer(root,b"zPos")==0,"chunk position")
    kind,(sub,entries)=root[b"block_entities"]
    check((kind,sub,len(entries))==(9,10,32),"fixture")
    lookup={(integer(t,b"x"),integer(t,b"y"),integer(t,b"z")):t for t in entries}
    result=[]
    for x,z in d.POINTS:
        total=0
        for y in (4,5,6,7):
            tag=lookup[x,y,z]
            block=b"minecraft:hopper" if y==6 else b"minecraft:barrel"
            check(tag[b"id"]==(8,block),"block type")
            cells=inventory(tag)
            if cells:
                check(cells=={0:("minecraft:stone" if y==4 else "minecraft:cobblestone",1)},"slot or value")
                total+=1
            check(not cells or y in (4,5),"not transferred")
            if y==4:
                result.append(int(bool(cells)))
        check(total==1,"conservation")
    return result


def pack(values):
    return sum(v*16**i for i,v in enumerate(values))


def oracle(j):
    # One independent scalar state for each lane. Power off at index 1 on ticks 6..8.
    work=[0]*8
    out=[0]*8
    records=[]
    for tick in range(1,12):
        occupied=pack([1-v for v in out])
        power=[int(i!=1 or not 6<=tick<=8) for i in range(8)]
        made=cancel=0
        for i in range(8):
            if out[i] or not power[i]:
                continue
            work[i]=min(8,work[i]+1)
            if work[i]<8:
                continue
            if tick==8 and i==0:
                cancel=1
                continue
            out[i]=1
            work[i]=0
            made|=1<<i
        records.append((occupied,pack(power),pack(work),cancel,made))
    if j=="cut":
        return records[:5]
    if j=="resume":
        return records[5:]
    if j=="whole":
        return records
    return []


def verify(path,j):
    text=(path/(j+".txt")).read_text(encoding="ascii")
    check(("CHRONON tickHook=1" in text)==(j in HOOK) and
          ("CHRONON module=example.LineModule" in text)==(j in ACTIVE),"module identity")
    check("BARRIER_saved" in text,"save command")
    if j in HOOK:
        check(f"CHRONON installed={int(j in ACTIVE)}" in text,"discovery")
    if j=="seed":
        check("ALL_FED" in text,"hopper fixture")
    armed=re.findall(r"LINE armed=(\d+)",text)
    check(armed==([str(pack([5]*8) if j=="resume" else 0)] if j in ACTIVE else []),"load")
    check(text.count("LINE cancel=1")==int(j in ("resume","whole")),"cancel command")
    events=re.findall(r"LINE tick=(\d+) time=(\d+) occupied=(\d+) power=(\d+) work=(\d+) canceled=(\d+) made=(\d+)",text)
    actual=[]
    for k,row in enumerate(events,1):
        step,time,*values=map(int,row)
        check(step==k and (k==1 or time==int(events[0][1])+k-1),"missing turn")
        actual.append(tuple(values))
    check(actual==oracle(j),"state or microtiming "+j)
    disk=load((path/(j+".bin")).read_bytes())
    check(disk==[int(j in ("resume","whole","inspect"))]*8,"world side effects")
    stored=phase(path/(j+".dat")) if j in SAVED else -1
    check(stored==(pack([5]*8) if j=="cut" else 0 if j in SAVED else -1),"storage")
    return dict(job=j,hook=int(j in HOOK),module=int(j in ACTIVE),turns=len(actual),
                cancels=sum(a[3] for a in actual),stone=sum(disk),cobble=8-sum(disk),phase=stored)


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,["scalar.txt"]+[j+s for j in JOBS for s in (".bin",".txt")]+[j+".dat" for j in SAVED])
    check(re.fullmatch(r"checked=109072 negative=[1-9]\d*\n",(path/"scalar.txt").read_text()),"scalar oracle")
    check(m["sources"]==d.sources() and m["jobs"]==list(JOBS) and m["base_world"]==d.BASE
          and m["flags"]==lab.FLAGS and m["properties"]==d.PROPS and len(m["libraries"])>1,"environment")
    write(dict(summary=[verify(path,j) for j in JOBS]),out)


if __name__=="__main__":
    cli(report)
