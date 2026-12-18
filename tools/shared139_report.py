"""Reconstruct callbacks, physical commits, comparator checks and NBT from two independent barrels."""
import gzip
import json
import re
from itertools import zip_longest

import shared139_runs as d
from shared139_runs import check,nbt
from vanilla127_report import cli,integer,inventory,old,write

HEADER=["CHRONON module=alpha.First","CHRONON module=beta.Second","CHRONON modules=2",
        "CHRONON comparatorHook=1","CHRONON tickHook=1","CHRONON installed=2","BARRIER_freeze"]
# Pairs execute the same *logical* actions. X vetoes B, D drains the receiver, I reads physical inventory.
PLAN={1:"ADX",2:"AB",5:"D",8:"AIB",9:"AX",12:"D",15:"A-B",16:"AB"}


def model(policy):
    """Scalar inventory oracle plus a single pending delayed comparator update, valid for this fixture."""
    slots=[[6,6,0,0],[6,6,0,0]]
    disk=[0,0]
    signal=0
    due=None
    for t in range(1,19):
        if t==due:
            signal=int(disk[0]>0)
            due=None
        lines=[]
        writes=[0,0]
        plan=PLAN.get(t,"")

        def emit(op):
            lines.append("SH "+op)

        def event(i,op):
            check(sum(slots[i])==12 and all(0<=n<=64 for n in slots[i]),"mass")
            emit(f"op={i}/{op}/"+"/".join(map(str,slots[i])))

        def publish(i):
            nonlocal due
            n=slots[i][2]
            if disk[i]==n:
                return
            writes[i]+=1
            disk[i]=n
            if i==0:
                # Each setItem + explicit setChanged pair enters the instrumented method twice.
                for _ in range(2):
                    emit(f"notice={n} signal={signal}")
                if due is None and signal!=int(n>0):
                    due=t+2
            emit(f"write={i}/2/{n}")

        def move(i,src,dst,n):
            for k,delta in ((src,-n),(dst,n)):
                slots[i][k]+=delta
                if k!=2:
                    emit(f"write={i}/{k}/{slots[i][k]}")
                elif policy=="P" or (policy=="C" and i==0):
                    publish(i)

        if "A" in plan:
            for i in range(2):
                move(i,0,2,1)
                event(i,"P0")
                if "X" in plan or "I" in plan or "-" in plan:
                    emit(f"watch={i}/1")
        for i in range(2):
            seen=slots[i][2]
            emit(f"read={i}/{seen}")
            if "-" in plan:
                emit(f"watch={i}/0")
            if "X" in plan or "I" in plan:
                emit(f"gate={seen}")
            if "I" in plan:
                publish(i)
                emit(f"inspect={i}/{seen}/{int(seen>0)}")
            if "D" in plan:
                move(i,2,3,seen)
                event(i,"D")
            if "X" in plan:
                event(i,"X1")
            if "B" in plan:
                move(i,1,2,1)
                event(i,"P1")
        for i in range(2):
            publish(i)
            event(i,f"E{writes[i]}")
        check(slots[0]==slots[1],"pair")
        yield lines,tuple(slots[0]),signal,due


def compare(want,actual,job):
    for pos,(a,b) in enumerate(zip_longest(want,actual),1):
        check(a==b,f"{job} line {pos}: {a!r} != {b!r}")


def observations(rows,mode):
    """Compare independent raw runs, without using the scalar model to project their results."""
    for line in rows:
        if not line.startswith("SH ") or line.startswith("SH arm="):
            continue
        line=re.sub(r" time=\d+","",line)
        if mode!="all":
            if line.startswith("SH write=1/2/"):
                continue
            line=re.sub(r"(/E)\d+/",r"\1/",line)
        if mode=="inventory":
            if line.startswith(("SH notice=","SH write=0/2/")):
                continue
            line=re.sub(r" signal=\d+","",line)
        yield line


def disk(path,label,step):
    root=nbt.compound(nbt.decode((path/(label+".bin")).read_bytes()))
    check(integer(root,b"xPos")==integer(root,b"zPos")==0,"chunk")
    check(root[b"block_ticks"]==(9,(0,[])),"pending ticks")
    kind,(sub,blocks)=root[b"block_entities"]
    check((kind,sub,len(blocks))==(9,10,9),"block entities")
    cells={tuple(integer(e,k) for k in (b"x",b"y",b"z")):e for e in blocks}
    if step:
        tag=nbt.compound(gzip.decompress((path/(label+".dat")).read_bytes()))
        contents=tag[b"data"][1][b"contents"][1]
        check(set(contents)=={b"shared"} and set(contents[b"shared"][1])=={b"phase"}
              and integer(contents[b"shared"][1],b"phase",4)==step,"storage")
        _,slots,signal,due=list(model("P"))[step-1]
        check(due is None,"checkpoint while pending")
    else:
        slots,signal=(6,6,0,0),0
    for z in (4,10):
        for i,x in enumerate((2,5,8,11)):
            item="minecraft:cobblestone" if i<2 else "minecraft:stone"
            e=cells[x,4,z]
            check(e[b"id"]==(8,b"minecraft:barrel") and
                  inventory(e)==({0:(item,slots[i])} if slots[i] else {}),"barrel "+label)
    comp=cells[9,4,4]
    check(comp[b"id"]==(8,b"minecraft:comparator") and integer(comp,b"OutputSignal")==signal,"comparator NBT")
    return 2*sum(slots[2:])


def trace(job,actual):
    if job in ("seed","inspect"):
        compare(["BARRIER_freeze","BARRIER_"+("placed" if job=="seed" else "inspect"),"BARRIER_saved"],actual,job)
        return []
    start=7 if job.endswith("resume") else 0
    end=7 if job.endswith("cut") else 18
    arm=re.fullmatch(f"SH arm={start} policy={job[0]} time=(\\d+)",actual[len(HEADER)])
    check(arm is not None,"arming")
    clock=int(arm[1])
    want=HEADER+[arm[0],"BARRIER_arm"]
    result=[]
    for step,(lines,slots,signal,_) in enumerate(list(model(job[0]))[start:end],start+1):
        want.extend([f"SH tick={step} time={clock+step-start} signal={signal}",*lines,
                     f"SH done={step} signal={signal}"])
        result.append(dict(job=job,tick=step,a=slots[0],b=slots[1],shared=slots[2],drain=slots[3],
                           signal=signal,checks=sum(s.startswith("SH notice=") for s in lines),
                           watched=sum(s.startswith("SH write=0/2/") for s in lines),
                           isolated=sum(s.startswith("SH write=1/2/") for s in lines),
                           writes=sum(s.startswith("SH write=") for s in lines),
                           cancels=sum("/X1/" in s for s in lines)))
    compare([*want,"BARRIER_saved"],actual,job)
    return result


def report(root,out):
    path=root/"runs"
    names=[j+".txt" for j in d.JOBS]
    names.extend(j+p+s for j in d.JOBS for p in ("","-flush") for s in (".bin",".dat") if j!="seed" or s==".bin")
    m=old.manifest(path,names)
    ref=json.loads((d.v.EXP/"runs/manifest.json").read_text(encoding="utf8"))
    check(m["jobs"]==d.JOBS and m["base_world"]==d.BASE and m["sources"]==d.sources() and
          set(m["worlds"])==set(d.JOBS) and all(m[k]==ref[k] for k in ("properties","flags","libraries","bundle","mappings"))
          and set(m["modules"])=={"alpha.jar","beta.jar"} and len(set(m["modules"].values()))==2,"environment")
    data={j:(path/(j+".txt")).read_text(encoding="ascii").splitlines() for j in d.JOBS}
    for policy in "PC":
        joined=data[policy+"cut"]+data[policy+"resume"]
        compare(observations(data[policy+"whole"],"all"),observations(joined,"all"),policy+" cold")
    compare(observations(data["Pwhole"],"watched"),observations(data["Cwhole"],"watched"),"guarded")
    compare(observations(data["Pwhole"],"inventory"),observations(data["Uwhole"],"inventory"),"inventory")
    rows=[]
    summary=[]
    for j in d.JOBS:
        records=trace(j,data[j])
        end=0 if j=="seed" else 7 if j.endswith("cut") else 18
        saved=disk(path,j,end)
        check(saved==disk(path,j+"-flush",end),"pre-stop")
        rows.extend(records)
        total={k:sum(x[k] for x in records) for k in ("cancels","watched","isolated","writes","checks")}
        summary.append(dict(job=j,ticks=len(records),**total,signals="".join(str(x["signal"]) for x in records),
                            disk_stone=saved))
    whole={s["job"]:s["signals"] for s in summary}
    check(whole["Pwhole"]==whole["Cwhole"] and
          [i for i,(x,y) in enumerate(zip(whole["Pwhole"],whole["Uwhole"]),1) if x!=y]==[3],"negative control")
    write(dict(summary=summary,ticks=rows),out)


if __name__=="__main__":
    cli(report)
