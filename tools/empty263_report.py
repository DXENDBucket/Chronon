"""Check when the proof fired and compare every field of each saved centre."""
import csv
from collections import defaultdict
from unittest.mock import patch
import repeat263_runs as repeat
import empty263_runs as d
import scout256_report as s
from scout256_report import prev,check,cli
from terrain255 import unpack


def audit(tables,j,path,result,origin=None):
    s.audit(tables,j,path,result)
    with (path/f"{j}-proof.csv").open(encoding="ascii") as f:
        rows=list(csv.DictReader(f))
    d.validate(j,rows)
    if rows:
        expected={(x,z) for x in range(-1,8) for z in (-1,0)}
        check(len(rows)==len(expected) and {(int(r["rx"]),int(r["rz"])) for r in rows}==expected and
              len({r["workerWrites"] for r in rows})==1 and not any(int(r["old"]) for r in rows),"unexpected region")
        for r in rows:tables["proof"].append(dict(job=j,**r))
        remote=[r for r in rows if int(r["rx"])>0]
        check(all(int(r["rx"])>0 or not int(r["eligible"]) for r in rows),"spawn certificate")
        tables["work"].append(dict(job=j,remote=len(remote),eligible=sum(int(r["eligible"]) for r in remote),
            visitors=sum(1 if int(r["skip"]) else 1024 for r in remote),
            producer_ns=sum(int(r["ns"]) for r in remote),writes=rows[0]["workerWrites"]))
    for i in range(1,8):
        raw=(path/f"{j}-site{i}.bin").read_bytes()
        source=((origin or path)/f"{d.JOBS[0]}-site{i}.bin").read_bytes()
        v=unpack(raw,32*i)
        a,b=(d.nbt.compound(d.nbt.decode(x)) for x in (source,raw))
        changed={k for k in set(a)|set(b) if a.get(k)!=b.get(k)}
        fields=changed-{b"InhabitedTime",b"LastUpdate"}
        # The extra light-only section below the build limit already varies between two original scans.
        def terrain(t):
            layers=t[b"sections"][1][1].copy()
            pad={b"Y":(1,b"\xfb"),b"SkyLight":(7,bytes(2048))}
            exists=pad in layers
            if exists:layers.remove(pad)
            return exists,layers
        before,left=terrain(a)
        after,right=terrain(b)
        if before!=after and left==right:fields.discard(b"sections")
        check(v["status"]=="minecraft:full" and not fields,f"saved centre {j} {i} {fields}")
        tables["terrain"].append(dict(job=j,**v,sky_pad=int(after),different=" ".join(k.decode("ascii") for k in sorted(changed))))


def incomplete(path,j,tables):
    """The launch receipts are lost. Check the remaining evidence, never credit this as a pair."""
    r=prev.r
    check(j=="0EM" and all((path/f"{j}-{k}.txt").read_text().strip()=="Stopping!"
          for k in ("ChrononTest","ChrononTwo")),"unrecognized missing receipts")
    raw=(path/f"{j}-timing.txt").read_text()
    for k in ("ChrononTest","ChrononTwo"):
        check(raw.index(k+" joined the game")<raw.index("READY 520")<raw.index("LIVE measured 768")<
              raw.index(k+" left the game"),"session")
    rd=lambda stem:prev.read(path/f"{j}{stem}.csv.gz")
    prev.cadence(rd("-pace233"),8)
    rows,loop,data=rd(""),rd("-loop"),rd("-cover")
    r.prev.validate(rows,loop,"N",2,[])
    r.validate_cover(data,loop)
    check(any(v["accepted"] for v in rd("-receive")),"missing actual packet")
    result=rows,loop,r.prev.b.disk(path,j,"GQ"),[],data
    r.summarize(tables,j,result,default_space=False)
    return result


def report(root,out):
    r=prev.r
    tables=defaultdict(list)
    origin=None
    for path,module in ((root/"runs",d),(root/"repeat/runs",repeat)):
        files=r.names(module.JOBS,prev.p.scene)
        for j in module.JOBS:
            files.extend(f"{j}-{k}.csv.gz" for k in ("pace233","player242","stacks242","visit","receive","tail247"))
            files.extend((f"{j}-agent.txt",f"{j}-proof.csv"))
            files.extend(f"{j}-unvisited{i}.{suffix}" for i in (8,9) for suffix in ("txt","bin"))
            files.extend(f"{j}-site{i}.bin" for i in range(1,8))
        meta=r.metadata(path,files,module.JOBS,module.sources(),prev.p.scene)
        if origin is None:
            origin=meta
            tables["stock"].append(r.prev.old.seed(path))
        check(all(meta[k]==origin[k] for k in ("snapshot","flags","java","port","os","cpu")),"other runtime")
        with patch.object(prev.p.p,"validate",prev.cadence),patch.dict(prev.p.d.prev.ISLANDS,dict(E=8,S=8,B=8)):
            for j in module.JOBS:
                lost=j=="0EM" and (path/f"{j}-ChrononTwo.txt").read_text().strip()=="Stopping!"
                result=incomplete(path,j,tables) if lost else prev.p.one(path,j,tables)
                prev.trace(tables,j,path,result,j[1],[])
                audit(tables,j,path,result,root/"runs")
                tables["trial"][-1].update(receipts=int(not lost),primary=int(j[0]!="0"))
                if j!=module.JOBS[0]:prev.differences(tables,path,[module.JOBS[0],j],cover=False)
        for i in sorted({j[0] for j in module.JOBS}):
            a,b=i+"BM",i+"EM"
            prev.differences(tables,path,[a,b])
            for j in (a,b):
                first=next(r for r in tables["trial"] if r["job"]==j)
                second=next(r for r in tables["summary"] if r["job"]==j and r["cycle"]==2)
                active=next(r for r in tables["after"] if r["job"]==j)
                late=next((r for r in tables["pressure"] if r["job"]==j and r["phase"]==5),None)
                core=next(r for r in tables["timing"] if r["job"]==j and r["scope"]=="loop" and
                          r["scene"]==r["part"]=="all")
                tables["paired"].append(dict(job=j,primary=first["primary"],receipts=first["receipts"],
                    **{k[:-3]+"_ms":first[k]/1000 for k in ("mean_us","p50_us","p95_us","p99_us","max_us","cpu_us")},
                    cycles=core["cycles"],over50=first["over50"],first_ms=first["get_ns"]/1e6,
                    second_ms=second["get_ns"]/1e6,clear=first["clear"],both=first["both"],again=second["both"],
                    unload_ms=first["unload_ns"]/768e6,unloads=first["unloads"],simulations=first["simulations"],
                    GB=first["alloc_B"]*768/1e9,tail_GB=active["alloc"]/1e9,tail_s=active["span"]/1e9,
                    last10=active["last10"],last_ms=late["mean_us"]/1000 if late else "",
                    last_calls=late["submitted"] if late else "",last_unload=late["unloading"] if late else ""))
    prev.write({k:v for k,v in tables.items() if v},out)


if __name__=="__main__":cli(report)
