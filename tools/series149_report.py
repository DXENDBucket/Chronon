"""Check both sides of each original event and all actual transitions, including terminal drain."""
import gzip
import json
from unittest.mock import patch

import series149_runs as d
import scale147_report as high
from line48_report import nbt,integer,inventory
from scale147_report import history,prior,check,write,cli,prev
from joint128_report import inventory_check
from group142_report import full,pairs

CUTS=(16,496,504,512,520,528,1024,1032)


def boundaries(tag):
    check(len(tag)==len(CUTS)*24,"cuts")
    for k in CUTS:
        for done in (0,1):
            for offset in (-1,0,1):
                name=f"{k}_{done}_{offset}_"
                def block(kind):
                    ty,value=tag[(name+kind).encode()]
                    check(ty==10,"block")
                    return value
                past=offset<0
                current=offset==0
                made=k//8-2+int(past or current and done)
                work=0 if past or current and done else 8 if current else 7
                raw=max(0,(64-(k//8)%64 if k<1024 else 0)-int(past))
                press=int(not(current and done or past and k==1032))
                pipe=int(k<1032 and not (k==1024 and past))
                cooldown=(0 if k==1032 else 8) if past else 1
                check(integer(block("press"),b"Work")==work,"work "+name)
                check(integer(block("pipe"),b"TransferCooldown")==cooldown,"cooldown "+name)
                for kind,count in (("raw",raw),("press",press),("pipe",pipe),("sink",made)):
                    item="minecraft:stone" if kind=="sink" else "minecraft:cobblestone"
                    expect={i:(item,min(64,count-64*i)) for i in range((count+63)//64)}
                    check(inventory(block(kind))==expect,"inventory "+name+kind)
                yield dict(step=k,after=done,offset=offset,work=work,cooldown=cooldown,
                           source=raw,hopper=pipe,input=press,stone=made)


def verify(rows,c,job,chunks,capture=False,*,strategy=None,last=False):
    n,stacks,_=c
    stop=stacks*512
    for r in rows:
        k=r["step"]
        mode=int(job.endswith("C")) if strategy is None else strategy
        check(r["series"]==mode,"strategy")
        due=16<=k<stop and k%8==0
        fast=n*int(mode and (due if last else d.eligible(k,stop)))
        check(r["moved"]==fast and r["direct"]==r["avoided"]==n*due-fast,"due path")
        check(r["cycled"]==n*int(d.eligible(k,stop) and not fast),"host circulation")
        check(r["projected"]==n*int(8<k<stop and k%8!=0) and
              r["restored"]==n*int(k==stop),"group clock")
        check(r["products"]==r["made"] and r["checks"]==9*int(r["made"]>0)
              and r["retired"]==0 and r["prefix"]==r["slots"]==0,"publication")
        check(r["cuts"]==r["encodes"] and (0<r["learned"]<=128*r["cuts"] and r["repeated"]>0
              if r["cuts"] else r["learned"]==r["repeated"]==0),"dictionary")
        if stacks==24 and r["cuts"]:
            inventory_check(r)
        extra=capture and k in CUTS
        v=max(0,k//8-1)
        def slots(x):
            return (max(x,0)+63)//64
        observed=3*(slots(v)+slots(v-1)) if extra else 0
        before,after=slots((k-1)//8-1),slots(v)
        count=r["encodes"]
        expected={(n//chunks)*(i*before+(count-i)*after) for i in range(count+1)}
        check(r["exports"]==count*(n//chunks)+6*int(extra) and r["items"]-observed in expected,
              "sink export "+str(k))
    check(rows[-1]["pending"]==0 and rows[-1]["issued"]==rows[-1]["completed"],"completion")
    return dict(job=job,**{key:sum(r[key] for r in rows) for key in
                 ("made","attempts","moved","direct","cycled","turns","marks","dirty","writes",
                  "checks","views","products","exports","items","retired")})


def report(root,out):
    path=root/"boundary"
    m=json.loads((root/"runs/manifest.json").read_text())
    check(set(m["boundary"])=={j+".dat" for j in d.JOBS} and d.lab.manifest(path)==m["boundary"],"files")
    observations=[]
    work=[]
    with patch.object(d.batch,"annotate",d.annotate):
        for j,c,rows,clock,enc,gc,_ in history.read(root,prior.driver(d)):
            history.overlay(rows,enc,list(history.clocks(clock,gc)))
            work.append(verify(rows,c,j,16,True))
            tag=nbt.compound(gzip.decompress((path/(j+".dat")).read_bytes()))
            observations.extend(dict(job=j,**line) for line in boundaries(tag))
    write(dict(work=work,observations=observations),out)


if __name__=="__main__":
    cli(report)
