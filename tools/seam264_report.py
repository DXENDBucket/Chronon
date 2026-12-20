"""Audit actual query uses and saved 3x3 normal terrain around a marked edge."""
from collections import defaultdict
import csv
import json
import struct
from collections import Counter

import bitmap261_report as old
import seam264_runs as d
from seam264_runs import nbt,check
from visit255_report import cli,write


def decode(path,j,x,z):
    record=(path/f"{j}-{x}-{z}.bin").read_bytes()
    t=nbt.compound(nbt.decode(record))
    def number(k):return int.from_bytes(t[k][1],"big",signed=True)
    check((number(b"xPos"),number(b"zPos"))==(x,z) and t[b"Status"][1]==b"minecraft:full","location")
    return t


def layers(t,k):
    return {v[b"Y"][1]:v[k] for v in t[b"sections"][1][1] if k in v}


def unpack(tag):
    q=tag[1]
    palette=[(v[b"Name"][1].decode(),tuple(sorted(v.get(b"Properties",(10,{}))[1].items())))
             for v in q[b"palette"][1][1]]
    if len(palette)==1:return [palette[0]]*4096
    width=max(4,(len(palette)-1).bit_length())
    count=64//width
    words=list(v[0] for v in struct.iter_unpack(">Q",q[b"data"][1]))
    check(len(words)==(4096+count-1)//count,"invalid states")
    return [palette[(words[i//count]>>((i%count)*width))&((1<<width)-1)] for i in range(4096)]


def compare(tables,j,x,z,a,b):
    left,right=[layers(r,b"block_states") for r in (a,b)]
    check(left.keys()==right.keys(),"missing section")
    diff=Counter()
    for y in sorted(left):
        if left[y]==right[y]:continue
        for i,(u,v) in enumerate(zip(unpack(left[y]),unpack(right[y]),strict=True)):
            if u!=v:diff[(u[0],v[0])]+=1
    for (u,v),n in sorted(diff.items()):
        tables["blocks"].append(dict(job=j,x=x,z=z,reference=u,actual=v,count=n))
    return sum(diff.values())


def report(root,out):
    path=root/"runs"
    meta=json.loads((path/"manifest.json").read_text())
    files=d.lab.manifest(path)
    del files["manifest.json"]
    check(files==meta["files"] and d.sources()==meta["sources"],"manifest")
    tables=defaultdict(list)
    results={}
    for j in d.JOBS:
        t=defaultdict(list)
        check((path/f"{j}-input.bin").read_bytes()==d.record(j!="plain"),"seed")
        calls,joins,regions=old.region_stats(t,j,path)
        for r in t["regions"]:tables["regions"].append(dict(job=j,**r))
        active=[v for v in regions.values() if v["bits"]]
        check(len(active)==int(j!="plain") and all((v["rx"],v["rz"],v["bits"])==(15,0,1<<63)
            for v in active),"wrong marker")
        batch=[q for q in calls.values() if 490<=q["x"]<=532 and -20<=q["z"]<=22]
        check(batch,"missing new terrain")
        decisions={}
        for q in sorted(batch,key=lambda v:(v["x"],v["z"],v["r"],v["id"])):
            x,z,r=q["x"],q["z"],q["r"]
            hit=int(j!="plain" and max(abs(x-511),abs(z-1))<=r)
            check(hit==q["old"],"used at wrong location")
            decisions[x,z,r]=hit
            tables["uses"].append(dict(job=j,x=x,z=z,r=r,id=q["id"],ns=q["begin"],answer=q["old"],
                joins=len(joins[q["id"]])))
        results[j]=decisions
        with (path/f"{j}-proof.csv").open() as f:proof=list(csv.DictReader(f))
        check((not proof)==(j!="shadow"),"shadow evidence")
        if proof:
            check(len(proof)==len(regions) and all(v["mode"]=="S" and v["skip"]==v["aborted"]=="0"
                for v in proof),"shadow mismatch")
            centre,=[v for v in proof if (v["rx"],v["rz"])==("15","0")]
            check(centre["old"]=="1" and centre["eligible"]=="0","old region skipped")
            tables["proof"].extend(proof)
        tables["generation"].append(dict(job=j,calls=len(batch),distinct=len(decisions),
                old=sum(decisions.values()),across=sum(x>=512 and old for (x,z,r),old in decisions.items()),
                predicted=sum(int(v["eligible"]) for v in proof)))
    check(results["mixed"]==results["shadow"] and tables["generation"][-1]["across"],"different mixed consumers")
    for j in (*d.JOBS,"cold"):
        check(meta["marks"][j]==["Done (","[Server] GRID_OK","Saved the game","All dimensions are saved"],"run")
        for x,z in d.GRID:
            a,b=[decode(path,k,x,z) for k in ("mixed",j)]
            row=dict(job=j,x=x,z=z,tag=int(b"blending_data" in b))
            for k in ("block_states","biomes","SkyLight","BlockLight"):
                row[k]=int(layers(a,k.encode())!=layers(b,k.encode()))
            for k in ("Heightmaps","structures","block_entities","block_ticks","fluid_ticks"):
                row[k]=int(a.get(k.encode())!=b.get(k.encode()))
            row["different_blocks"]=compare(tables,j,x,z,a,b)
            tables["terrain"].append(row)
    check(any(v["job"]=="plain" and v["x"]==512 and v["Heightmaps"] and v["block_states"]
              for v in tables["terrain"]),"ineffective fixture")
    write(tables,out)


if __name__=="__main__":cli(report)
