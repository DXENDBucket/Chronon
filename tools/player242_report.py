"""Resolve nested waits against actual player and synchronous chunk coordinates."""
import csv
import gzip
import math
from collections import defaultdict
from unittest.mock import patch
import player242_runs as d
import pace233_report as p
from pace233_report import r,check,read,write,cli


def records(path):
    with gzip.open(path,"rt",encoding="ascii") as f:return list(csv.DictReader(f))


def scene(j):
    return "M" if len(j)==3 else j[-1]


def overlap(group,t,people,stack):
    poses={}
    for v in group:
        pos=(v["px"],v["pz"])
        check(poses.setdefault(v["player"],pos)==pos,"different entry positions")
    check(len(poses)==people and len(set(poses.values()))==len(poses),"positions")
    waits=sum(v["ns"] for v in group)
    inner=sum(v["ns"] for v in group if v["level"]>=0)
    check(waits<=t["player_ns"] and waits<=t["park_ns"]-t["idle"],"player nested wait")
    check(waits>=max(0,t["player_ns"]+t["park_ns"]-t["idle"]-t["span"]),"overlap bound")
    if stack is not None:
        check("aqv.m/" in stack and "bph.A/" in stack,"player caller")
    return poses,waits,inner


def one(path,j,tables):
    moving=len(j)==3
    cmd=read(path/(j+"-pace233.csv.gz")) if moving else []
    targets=p.validate(cmd,d.prev.ISLANDS[j[1]]) if moving else None
    with patch.object(r,"people",lambda _:team):
        team=[] if j[-1] in ("B","S") else (["ChrononTest","ChrononTwo"] if scene(j)=="M" else ["ChrononTest"])
        result=r.one(path,j,second_positions=targets)
    r.summarize(tables,j,result,default_space=False)
    rows,loop,_,_,cover=result
    samples=records(path/(j+"-player242.csv.gz"))
    raw=records(path/(j+"-stacks242.csv.gz"))
    stacks={int(v["step"]):v["methods"] for v in raw}
    check(len(raw)==len(stacks),"stack identity")
    grouped=defaultdict(list)
    for sample in samples:
        v={k:(float(n) if k in ("px","pz") else int(n)) for k,n in sample.items()}
        check(1<=v["step"]<=768 and v["player"]>0 and v["ns"]>=0 and v["level"]>=-1 and
              v["create"] in (0,1) and v["parks"]>=0 and (v["parks"] or not v["ns"]),"item")
        grouped[v["step"]].append(v)
    check(set(stacks)=={step for step,g in grouped.items() if any(v["parks"] for v in g)},"first stack")
    changes=0
    last=None
    for i,t in enumerate(loop,1):
        group=grouped[i]
        poses,waits,inner=overlap(group,t,len(team),stacks.get(i))
        if moving:
            check((12.5,3.5) in poses.values(),"stationary player")
            pos=next(v for v in poses.values() if v!=(12.5,3.5))
            if last and last!=pos:changes+=1
            last=pos
        if waits:
            worst=max(group,key=lambda x:x["ns"])
            tables["waits"].append(dict(job=j,step=i,player=worst["player"],px=worst["px"],pz=worst["pz"],
                x=worst["x"],z=worst["z"],level=worst["level"],create=worst["create"],worst_ns=worst["ns"],
                wait_ns=waits,inner_ns=inner,loop_ns=t["span"]-t["idle"]-t["yield_ns"],player_ns=t["player_ns"],
                unload_ns=t["unload_ns"],previous_target=cmd[i-2]["x"] if moving and i>1 else 0,
                first_stack=stacks[i]))
    costs=list(r.prev.costs(rows,loop))
    for w in range(6):
        sl=slice(w*128,(w+1)*128)
        group=[v for v in tables["waits"] if v["job"]==j and (v["step"]-1)//128==w]
        items=[v for t in range(w*128+1,(w+1)*128+1) for v in grouped[t] if v["level"]>=0 and v["parks"]]
        tables["pressure"].append(dict(**r.prev.f.timing(j,"w"+str(w),"all",costs[sl]),
            sprint=int(j[-1] in "SE"),players=len(team),phase=w,
            accepted=sum(v["ns"]>0 for v in cmd[sl]),changes_run=changes,park_ticks=len(group),
            park_over50=sum(v["wait_ns"]>50000000 for v in group),park_ns=sum(v["wait_ns"] for v in group),
            chunk_park_ns=sum(v["inner_ns"] for v in group),
            same_column_ns=sum(v["ns"] for v in items if (v["x"],v["z"])==(math.floor(v["px"]/16),math.floor(v["pz"]/16))),
            targets=len({(v["x"],v["z"]) for v in items}),player_ns=sum(t["player_ns"] for t in loop[sl]),
            **{k:sum(t[k] for t in cover[sl]) for k in ("simulated","sent","submitted","unloading","ready","saveChecks")}))
    return result


def report(root,out):
    path=root/"runs"
    tables=defaultdict(list)
    tables["stock"].append(r.prev.old.seed(path))
    files=r.names(d.JOBS,scene)+[j+"-"+stem+".csv.gz" for j in d.JOBS for stem in ("player242","stacks242")]
    files.extend(j+"-pace233.csv.gz" for j in d.JOBS if len(j)==3)
    r.metadata(path,files,d.JOBS,d.sources(),scene)
    for j in d.JOBS:one(path,j,tables)
    write(tables,out)


if __name__=="__main__":cli(report)
