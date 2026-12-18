"""Check the two published roots against vanilla NBT and every provider action after cold start."""
import json
import re
import cold162_runs as d
import lease151_report as oracle
from cold162_runs import codec,check
from checkpoint162 import nbt,integer
from shared139_report import compare,write,cli,old

PLAN=list(oracle.model("C"))


def decoded(raw):
    return nbt.compound(nbt.decode(raw))


def disk(path,label,step):
    record=decoded((path/(label+".bin")).read_bytes())
    if step:
        check(codec.phase((path/(label+".dat")).read_bytes())==step,"marker")
        _,slots,signal,due=PLAN[step-1]
    else:
        slots,signal,due=(6,6,0,0),0,None
    for _,i,e in codec.barrels(record):
        check(e[b"Items"]==codec.contents(slots[i]<<(8*i),i),"inventory "+label)
    _,(_,blocks)=record[b"block_entities"]
    comparator,=[t for t in blocks if t[b"id"]==(8,b"minecraft:comparator")]
    check(integer(comparator,b"OutputSignal")==signal,"analog")
    _,(_,ticks)=record[b"block_ticks"]
    check(len(ticks)==int(due is not None),"scheduled")
    if due is not None:
        t,=ticks
        check(t[b"i"]==(8,b"minecraft:comparator") and
              [integer(t,k) for k in (b"x",b"y",b"z",b"t")]==[9,4,4,due-step],"deadline")
    return dict(snapshot=label,phase=step,a=slots[0],b=slots[1],shared=slots[2],drain=slots[3],
                signal=signal,pending=(due-step) if due is not None else 0)


def bits(t):
    return sum(n<<(i*8) for i,n in enumerate(PLAN[t-1][1]))


def trace(job,actual,start,end):
    arm=actual[len(oracle.HEADER)]
    match=re.fullmatch(f"SH arm={start} policy=C time=(\\d+)",arm)
    check(match,"arm")
    expected=oracle.HEADER+[arm,"BARRIER_arm"]
    rows=[]
    for t in range(start+1,end+1):
        lines,slots,signal,due=PLAN[t-1]
        prefix=f"SH tick={t} time={int(match[1])+t-start} signal={signal}"
        expected.append(prefix)
        # The Java reference retained only in the previous JVM cannot be probed after a restart.
        lines=[line for line in lines if not (t==start+1 and line.startswith("SH expired="))]
        for line in lines:
            if line.startswith("SH overlay="):
                line+="/6" if line=="SH overlay=0/0/0" else "/4" if line.startswith("SH overlay=0") else "/0"
            expected.append(line)
        binds=8*int(t==start+1)
        refresh=2*sum(l.startswith("SH refresh=") for l in lines)
        checks=sum(l.startswith("SH notice=") for l in lines)
        read=8+binds+refresh*2+checks+sum(l.startswith("SH inspect=") or
                l.startswith("SH write=") and l.split("/")[1]!="2" for l in lines)
        expected.extend([f"SH acquire={binds}/{binds}/{refresh}/{read}",f"SH packed={t}/{bits(t)}/{bits(t)}",
                         f"SH done={t} signal={signal}"])
        rows.append(dict(job=job,tick=t,word=bits(t),signal=signal,checks=checks,refresh=refresh,
                         cancels=sum("/X" in l for l in lines),due=due or 0))
    expected.append("BARRIER_saved")
    compare(expected,actual,job)
    return rows


def report(root,out):
    path=root/"runs"
    files=[j+".txt" for j in d.JOBS]+["Ccut.pack","Cnext.pack","crash.txt"]
    files.extend(j+s+k for j in d.JOBS for s in ("","-flush") for k in (".bin",".dat") if j!="seed" or k==".bin")
    files.extend(j+"-boot"+k for j in ("Cseven","Ceight") for k in (".bin",".dat"))
    m=old.manifest(path,files)
    ref=json.loads((d.old.EXP/"runs/manifest.json").read_text())
    check(m["jobs"]==d.JOBS and m["base_world"]==d.BASE and
          set(m["worlds"])==set(d.JOBS) and m["sources"]==d.sources() and
          all(m[k]==ref[k] for k in ("libraries","modules","flags","properties","bundle","mappings")),"inputs")
    rows=[]
    snaps=[]
    origins=set()
    for j in d.JOBS:
        steps={"Cnext":7,"Cseven":7,"Ceight":8,"Ccontrol":8}
        start=steps.get(j,0)
        end={"seed":0,"Ccut":7,"Cnext":8}.get(j,18)
        actual=(path/(j+".txt")).read_text().splitlines()
        if j in ("inspect","seed"):
            oracle.prior.trace(j,actual)
        else:
            rows.extend(trace(j,actual,start,end))
            origins.add(int(actual[len(oracle.HEADER)].split("time=")[1])-start)
        for suffix in ("","-flush"):
            snaps.append(disk(path,j+suffix,end))
    check(len(origins)==1,"simulation advanced during startup")
    for name,t,job in (("Ccut",7,"Cseven"),("Cnext",8,"Ceight")):
        raw=(path/(name+".bin")).read_bytes()
        storage=(path/(name+".dat")).read_bytes()
        packet=(path/(name+".pack")).read_bytes()
        k,restored,active,words=codec.restore(packet)
        check((k,words,active)==(t,(bits(t),bits(t)),storage),"generation")
        check(decoded(restored)==decoded(raw)==decoded((path/(job+"-boot.bin")).read_bytes())
              and storage==(path/(job+"-boot.dat")).read_bytes(),"restore")
        snaps.append(disk(path,job+"-boot",t))
    crashes=[]
    for i,line in enumerate((path/"crash.txt").read_text().splitlines()):
        stage,rc,selected,sha,last=line.split(",")
        chosen=8 if stage=="selected" else 7
        raw=(path/("Cnext.pack" if chosen==8 else "Ccut.pack")).read_bytes()
        check((stage,int(rc),int(selected),sha,int(last))==
              (d.FAULTS[i],71+i,chosen,codec.digest(raw).hex(),8),"publication")
        crashes.append(dict(stage=stage,rc=rc,selected=chosen,after_retry=8))
    check(len(crashes)==4,"incomplete crash suite")
    write(dict(ticks=rows,snapshots=snaps,crashes=crashes),out)


if __name__=="__main__":
    cli(report)
