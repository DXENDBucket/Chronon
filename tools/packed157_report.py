"""Independent per-position decoder of the actual list frozen at each selected cut."""
import gzip
import json
from unittest.mock import patch

import packed157_runs as d
from packed157_runs import lab,check
from series149_report import history,prior,write,cli,nbt,integer,inventory

CUTS=(0,8,15,16,17,496,503,504,511,512,520,528,1016,1024,1032)
ROLES=(b"minecraft:barrel",b"stone_line:press",b"minecraft:hopper",b"minecraft:barrel")


def decode(t,k):
    kind,(sub,entries)=t
    check((kind,sub,len(entries))==(9,10,256),"entities")
    seen=set()
    made=max(0,k//8-1)
    raw=64*(1+int(k>=512))-min(128,k//8+1)
    work=k%8 if k>=8 else 0
    cool=0 if k==1032 else 8-k%8
    counts=(made,int(8<=k<1032),int(k<1024),raw)
    check(sum(counts)==64*(1+int(k>=512)),"mass")
    for cell in entries:
        x,y,z=(integer(cell,b) for b in (b"x",b"y",b"z"))
        check(0<=x<16 and 0<=z<16 and x%2==z%2==0 and 4<=y<=7 and
              (x,y,z) not in seen,"layout")
        seen.add((x,y,z))
        r=y-4
        check(cell[b"id"]==(8,ROLES[r]) and integer(cell,b"keepPacked",1)==0,"type")
        if r==1: check(integer(cell,b"Work")==work,"progress")
        if r==2: check(integer(cell,b"TransferCooldown")==cool,"cooldown")
        item="minecraft:stone" if r==0 else "minecraft:cobblestone"
        want={s:(item,min(counts[r]-64*s,64)) for s in range((counts[r]+63)//64)}
        check(inventory(cell)==want,"contents")
    return dict(step=k,entities=len(entries),stone=made,input=counts[1],hopper=counts[2],supply=raw,
                work=work,cooldown=cool)


def report(root,out):
    meta=json.loads((root/"runs/manifest.json").read_text())
    check(lab.manifest(root/"boundary")==meta["boundary"],"boundary digest")
    with patch.object(d.batch,"annotate",d.annotate):
        (j,c,rows,clock,enc,gc,_),=history.read(root,prior.driver(d))
    history.overlay(rows,enc,list(history.clocks(clock,gc)))
    a=nbt.compound(gzip.decompress((root/f"boundary/{j}.dat").read_bytes()))
    check(set(a)=={f"k{k}".encode() for k in CUTS},"cuts")
    observed=[decode(a[f"k{k}".encode()],k) for k in CUTS]
    count=0
    for r in rows:
        k=r["step"]
        count+=r["packed"]
        check(r["wire"]==r["meter"]==1 and r["probes"]==int(k in CUTS) and
              r["encodes"]+r["probes"]==r["cuts"]==r["packed"] and
              r["decodes"]==count and r["compared"]==r["records"]==256*r["packed"]
              and r["exports"]==65*r["packed"] and r["payload"]>r["records"]*50-1,
              "comparison")
        check(r["products"]==r["made"] and r["direct"]==r["cycled"]==0 and
              r["items"]*64==r["output"]*65 and
              (r["learned"]+r["repeated"])*64==65*r["logical"],"physical vs emitted")
    check(rows[-1]["pending"]==0 and count>len(CUTS),"drain")
    summary={k:sum(x[k] for x in rows) for k in ("made","attempts","encodes","probes","packed","payload",
             "compared","logical","output","exports","items","checks","views")}
    write(dict(observations=observed,verification=[dict(job=j,**summary)]),out)


if __name__=="__main__":
    cli(report)
