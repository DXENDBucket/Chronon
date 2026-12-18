"""Reconstruct every admission, release, history bit and ordered port observation for three strategies."""
from collections import defaultdict
import csv
from functools import lru_cache
import re

import switch183_runs as d
from observe182_report import old,cli,check,write,read,runtime,HEADER,inventory,chunk,ledger,SIZE,summary,SUFFIX

SCENES="host warm empty stride full fixed flip random foreign".split()
MODES={"R":"scan","S":"empty","A":"adapt"}
LENGTH=128


def bit(pair,pulse):
    h=(pair*0x9e3779b9+pulse*0x7f4a7c15)&0xffffffff
    h=((h^(h>>16))*0x7feb352d)&0xffffffff
    return (h^(h>>15))&1


def pattern(s,pulse,i):
    if s==1: return i<SIZE//2
    if s==3: return i%16==0
    if s==4: return True
    if s==5: return i%2==0
    if s==6: return i%2==pulse%2
    if s==7: return i%2==bit(i//2,pulse)
    return False


@lru_cache(None)
def reference():
    ready=[0]*SIZE
    previous=[0]*SIZE
    received=[0]*SIZE
    cases=[]
    for pulse in range(128):
        scene=1+pulse//16
        skips=calls=got=paid=hashcode=0
        for i in range(SIZE):
            give=ready[i]
            take=int(pattern(scene,pulse%16,i))
            occupied=take or scene==8
            b=previous[i]
            probe=(b%2==0)^(b in (5,10))
            skips+=probe and not occupied
            calls+=probe
            previous[i]=(2*b+occupied)%16
            received[i]+=give
            paid+=give
            got+=take
            hashcode=(hashcode*1000003+31*(31*(31*i+give)+take)+take)&((1<<64)-1)
            ready[i]=take
        cases.append((got,paid,skips,calls,hashcode if hashcode<2**63 else hashcode-2**64))
    check(sum(received)==401408 and not any(ready),"oracle completion")
    return cases,received


def audit(rows,arm):
    expected,_=reference()
    check(len(rows)==1152 and rows[0]["time"]%8==0,"alignment")
    tick0=rows[0]["time"]
    elapsed=t=accepted=delivered=0
    for i,r in enumerate(rows):
        s=i//LENGTH
        check(r["time"]==tick0+i and r["step"]==i+1 and r["active"]==(SIZE if s else 0),"step")
        check(elapsed<=r["begin"] and r["wall"]>0 and r["queue"]>=0 and
              all(r[k]>=0 for k in ("driver","host","clock","publish","world","cpu","alloc")) and
              sum(r[k] for k in ("driver","host","clock","publish","world"))<=r["wall"],"time")
        elapsed=r["begin"]+r["wall"]
        supply=work=paid=skips=h=checks=0
        if s and i%8==0:
            work,paid,predicted,_,h=expected[t]
            t+=1
            supply=SIZE if i==8*LENGTH else work
            checks=SIZE
            accepted+=work
            delivered+=paid
            skips={"S":SIZE-work if s!=8 else 0,"R":0,"A":predicted}[arm]
        check((r["wave"],r["production"])==(t,t*100000000),"timing of release")
        check((r["inserted"],r["taken"],r["sent"],r["admitted"],r["delivered"],r["work"],r["records"])==
              (supply,work,paid,accepted,delivered,accepted-delivered,accepted-delivered),"ownership")
        check(r["checks"]==checks and r["denied"]==0 and r["hash"]==h and r["shortcuts"]==skips,"observation")
        check(r["reads"]>=27*(checks-skips),"incomplete read")
    check(accepted==delivered==401408 and 56e9<elapsed,"paced schedule")


def disk(path,j):
    h,ids,cold=ledger(path/(j+".dat"))
    check(h==(SIZE,100000000,1,128,401408,401408) and ids==tuple(range(SIZE)) and not cold,"checkpoint")
    entities=chunk(path/(j+".bin"))
    for i,count in enumerate(reference()[1]):
        x,y,z=2+4*(i%4),i//64,(i//4)%16
        left,right=entities[x-1,y,z],entities[x+1,y,z]
        check(left[b"id"]==right[b"id"]==(8,b"minecraft:barrel") and
              inventory(left)=={26:("minecraft:stone",1)},"foreign")
        check(inventory(right)=={k:("minecraft:stone",min(64,count-64*k))
                                 for k in range((count+63)//64)},"stock "+str(i))


def report(root,out):
    path=root/"runs"
    m=old.manifest(path,[j+k for j in d.JOBS for k in SUFFIX])
    runtime(m)
    check(m["sources"]==d.sources() and m["jobs"]==d.JOBS and m["snapshot"],"schedule")
    tables=defaultdict(list)
    costs={}
    for j in d.JOBS:
        arm=j[-1]
        log=(path/(j+".txt")).read_text().splitlines()
        check(log[:5]==HEADER and log[-1]=="All dimensions are saved" and
              "input=401408 output=401408 pending=0" in log[6] and "mode="+MODES[arm]+" " in log[6] and
              log[6].endswith("production=12800000000"),"runtime")
        rows=read(path/(j+".csv.gz"))
        audit(rows,arm)
        disk(path,j)
        pauses=[float(n) for n in re.findall(r" Pause .*? ([\d.]+)ms",(path/(j+"-gc.txt")).read_text())]
        tables["process"].append(dict(job=j,span_ms=(rows[-1]["begin"]+rows[-1]["wall"])/1e6,
            pause_ms=sum(pauses),max_pause_ms=max(pauses,default=0),region_B=(path/(j+".bin")).stat().st_size,
            ledger_B=(path/(j+".dat")).stat().st_size))
        for k,name in enumerate(SCENES+["measured"]):
            sample=rows[k*LENGTH:(k+1)*LENGTH] if k<len(SCENES) else rows[2*LENGTH:]
            for part,obs in (("all",sample),("due",sample[::8]),("quiet",[r for n,r in enumerate(sample) if n%8])):
                r=summary(j,name,part,obs)
                tables["timing"].append(r)
                costs[j,name,part]=r
    for i in range(3):
        for name in SCENES+["measured"]:
            for part in ("all","due","quiet"):
                for arm in "RS":
                    a,b=[costs[str(i)+mode,name,part] for mode in (arm,"A")]
                    check(all(a[k]==b[k] for k in ("n","checks","inserted","taken","sent")),"work")
                    tables["pairs"].append(dict(pair=i,baseline=arm,scene=name,part=part,
                        **{k:round(a[k]-b[k],4) for k in ("mean_us","p50_us","p95_us","p99_us","world_us",
                                                         "driver_us","cpu_us","alloc_B","over50","reads")}))
    for i,(take,give,skips,calls,h) in enumerate(reference()[0]):
        tables["policy"].append(dict(pulse=i+1,scene=SCENES[1+i//16],take=take,give=give,host_calls=calls,
            vacant=skips,nonempty=calls-skips,missed_empty=(0 if i>=112 else SIZE-take)-skips,hash=h))
    write(tables,out)


if __name__=="__main__":
    cli(report)
