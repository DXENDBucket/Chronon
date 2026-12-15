"""Recheck terrain classifications, output fingerprints and paired encoding costs offline."""
import argparse
import csv
import hashlib
import json
import math
import zipfile
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median

import terrain
from deadline_report import require, write

MODES=("RAW","REUSE","POOL","HYBRID")
NATURAL=36
EXTRA=("prepare","submit","wait","main_cpu","worker_cpu","main_alloc","worker_alloc",
       "hits","jobs","copied","fallback")
FIELDS=("samples","mean","p50","p95","p99","max","over50_fraction","heap_max","cpu","alloc",*EXTRA)
PAIRS=(("RAW","REUSE"),("RAW","POOL"),("RAW","HYBRID"),("REUSE","HYBRID"),("POOL","HYBRID"))


def read(path):
    with path.open(newline="") as stream:
        return [{k:v if k=="mode" else int(v) for k,v in r.items()} for r in csv.DictReader(stream)]


def check_terrain(rows,generated):
    require(len(rows)==len(generated)==88,"terrain count")
    for i,(r,g) in enumerate(zip(rows,generated)):
        z,x=divmod(i,8)
        origin=[(0,n) for n in range(8)]+[(32,32),(-64,64),(96,-96)]
        require((r["x"],r["z"])==(origin[z][0]+x,origin[z][1]),r)
        for a in (r,g):
            require(0<=a["mask"]<2**24 and a["mask"].bit_count()==a["multi"]<=a["classified"]<=24,a)
            require(0<=a["biome_mask"]<2**24 and a["biome_mask"].bit_count()==a["biomes"]
                    and 0<=a["actual_biomes"]<=a["biomes"],a)
        require(all(r[k]==g[k] for k in ("x","z","multi","mask","hash","actual_biomes","biome_hash")),
                ("terrain changed",i,r,g))


def check_batches(rows,f,chunks,groups):
    expected=((r,p,(13*p+5*r+9*f)%36,s) for r in range(-8,24) for p in range(36) for s in range(4))
    hashes,hits={},{}
    for row,(r,p,id_,slot) in zip(rows,expected,strict=True):
        mode=MODES[(slot+r+f+id_)%4]
        require((row["round"],row["position"],row["scene"],row["slot"],row["mode"])==(r,p,id_,slot,mode),row)
        require(row["calls"]==384 and row["wall"]>0 and all(row[k]>=0 for k in EXTRA)
                and row["wall"]>=row["prepare"]+row["submit"]+row["wait"],row)
        require(hashes.setdefault(id_,row["hash"])==row["hash"],row)
        if mode in ("REUSE","HYBRID"):
            require(row["hits"]<=368 and hits.setdefault(id_,row["hits"])==row["hits"],row)
        else:
            require(row["hits"]==0,row)
        n=[id_]*8 if id_<25 else [c["classified"] for c in chunks[(id_-25)*8:(id_-24)*8]]
        jobs=copied=fallback=0
        if mode=="POOL":
            jobs,copied=24,368
        elif mode=="HYBRID":
            jobs=sum(min(3,k) for k in n if k>=2)
            copied=sum(k for k in n if k>=2)
            fallback=sum(k<2 for k in n)
        else:
            require(row["prepare"]==0,row)
        require((row["jobs"],row["copied"],row["fallback"])==(jobs,copied,fallback),row)
        if not jobs:
            require(row["submit"]==row["wait"]==0,row)
        if r>=0:
            for key in ([id_,NATURAL] if id_>=25 else [id_]):
                groups[key,mode].append(row)
    return hashes


def stats(rows):
    times=sorted(r["wall"] for r in rows)
    n=len(times)
    return [n,round(fmean(times),2),*(times[math.ceil(n*q/100)-1] for q in (50,95,99,100)),
            round(sum(t>50_000_000 for t in times)/n,7),max(r["heap"] for r in rows),
            *(round(fmean(r["main_"+k]+r["worker_"+k] for r in rows),2) for k in ("cpu","alloc")),
            *(round(fmean(r[k] for r in rows),2) for k in EXTRA)]


def compare(a,b):
    pairs=list(zip(a,b,strict=True))
    require(all((x["round"],x["scene"])==(y["round"],y["scene"]) for x,y in pairs),"pair order")
    return [len(a),round(median(y["wall"]/x["wall"] for x,y in pairs),6),
            median(y["wall"]-x["wall"] for x,y in pairs),sum(y["wall"]<x["wall"] for x,y in pairs)]


def check_snapshot(path,seed):
    with zipfile.ZipFile(path) as archive:
        require(json.loads(archive.read("seed.json"))==seed,"snapshot metadata")
        expected={"world/"+k:v for k,v in seed["world"].items()}
        expected["generated.csv"]=seed["terrain"]
        require(sorted(archive.namelist())==sorted([*expected,"seed.json"]),"snapshot entries")
        for name,digest in expected.items():
            require(hashlib.sha256(archive.read(name)).hexdigest()==digest,name)


def report(folder,out):
    meta=json.loads((folder/"manifest.json").read_text())
    seed=meta["seed"]
    snapshot=folder.parent/"snapshot.zip"
    if snapshot.exists():
        check_snapshot(snapshot,seed)
    lab=terrain.lab
    require(meta["sources"]==terrain.sources() and meta["flags"]==lab.FLAGS
            and seed["properties"]==terrain.PROPS and seed["java"]==json.loads(terrain.PREV.read_text())["java"]
            and seed["classes"]["research/deadlines/Terrain.class"]==meta["classes"]["research/deadlines/Terrain.class"],
            "source or runtime drift")
    names={"generated.csv"}|{f"{s}{f}.csv" for f in range(4) for s in ("batches","terrain")}
    require(meta["files"]=={n:lab.digest(folder/n) for n in names}
            and seed["terrain"]==meta["files"]["generated.csv"],"raw files")
    generated=read(folder/"generated.csv")
    chunks=read(folder/"terrain0.csv")
    check_terrain(chunks,generated)
    all_groups=defaultdict(list)
    per_process,summary,pairs,first=[],[],[],[]
    spikes=[]
    reference=None
    for f in range(4):
        require(read(folder/f"terrain{f}.csv")==chunks,"snapshot inputs")
        rows=read(folder/f"batches{f}.csv")
        groups=defaultdict(list)
        hashes=check_batches(rows,f,chunks,groups)
        if reference is None:
            reference=hashes
        require(hashes==reference,"NBT fingerprints differ across forks")
        spikes.extend([[f,*row.values()] for row in rows if row["wall"]>50_000_000])
        for row in rows[:4]:
            first.append([f,row["scene"],row["slot"],row["mode"],row["wall"]])
        for key,items in groups.items():
            per_process.append([f,*key,*stats(items)])
            all_groups[key].extend(items)
        for id_ in range(37):
            for a,b in PAIRS:
                pairs.append([f,id_,a,b,*compare(groups[id_,a],groups[id_,b])])
    for id_ in range(37):
        for mode in MODES:
            summary.append([id_,mode,*stats(all_groups[id_,mode])])
        for a,b in PAIRS:
            pairs.append(["all",id_,a,b,*compare(all_groups[id_,a],all_groups[id_,b])])
    out.mkdir(parents=True,exist_ok=True)
    fields=["scene","mode",*FIELDS]
    write(out,"summary.csv",fields,summary)
    write(out,"processes.csv",["fork",*fields],sorted(per_process))
    write(out,"first.csv",["fork","scene","slot","mode","wall"],first)
    write(out,"spikes.csv",["fork",*rows[0]],spikes)
    write(out,"pairs.csv",["fork","scene","base","candidate","samples","median_ratio","median_delta_ns","wins"],pairs)
    template=Path(__file__).with_name("terrain_view.html").read_text(encoding="utf8")
    data=dict(summary=[dict(zip(fields,row)) for row in summary],chunks=chunks,
              pairs=[row for row in pairs if row[2:4]==["REUSE","HYBRID"]])
    (out/"terrain.html").write_text(template.replace("__DATA__",json.dumps(data,separators=(",",":"))),
                                    encoding="utf8",newline="\n")
    print("Verified 88 chunks, 4 reloads, 18432 batches including warm-up.")
    for row in summary[-4:]:
        print(row[1],"natural p50/p95 ms",row[4]/1e6,row[5]/1e6)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.results,args.output or args.results.parent)
