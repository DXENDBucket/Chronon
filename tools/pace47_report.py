"""Offline reconstruction of paired paced ticks and exclusive stage times for experiment 47."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import fmean
import zipfile

import pace47_runs as host
from pace47_runs import check, lab
from sync_report import groups

PATHS="HIB"
SCENES={s[0]:tuple(map(int,s[1:])) for s in (line.split(",") for line in host.PLAN)}
PARTS=("move","query","simulation","tracking","chunk_other","entities","blocks","level_other",
       "levelEvents","children_other","serverEvents","save","outer")
STAGES=("children","levels","chunks","simulation","tracking","entities","blocks","levelEvents","serverEvents","save")


def provenance(root):
    data=json.loads((root/"manifest.json").read_text())
    reference=json.loads((host.REF/"environment.json").read_text())
    check(data["sources"]==host.sources(),"inputs")
    check(data["plan"]==host.PLAN and [tuple(t) for t in data["order"]]==host.JOBS,"plan")
    check(data["java"].split()==reference["java"].split() and
          data["flags"]==lab.FLAGS==reference["flags"] and lab.PROPS==reference["server_properties"],"host")
    check(lab.manifest(host.OLD/"src")==reference["src"],"reference")
    with zipfile.ZipFile(host.SNAP) as z:
        check({item.filename:hashlib.sha256(z.read(item)).hexdigest() for item in z.infolist()
               if not item.is_dir()}==reference["snapshot"],"snapshot")
    check(all(f"chronon/mixin/{name}.class" in data["classes"] for name in ["Tick47",*host.EXTRA]),"hooks")
    names={f"{f}-{k}.csv.gz" for f,o,k in host.JOBS}|{"verify.csv.gz"}
    check(set(data["files"])==names and all(data["files"][n]==lab.digest(root/n) for n in names),"raw files")
    check([set(column) for column in zip(*host.ORDERS)]==[set(PATHS)]*3,"rotations")


def timeline():
    return [(scene,t) for scene,(*_,warm,n) in SCENES.items() for t in range(-warm,n)]


def as_int(row):
    return {k:(v if k in ("path","phase","route") else int(v)) for k,v in row.items()}


def exclusive(s):
    """Inclusive clocks cover direct, disjoint children. Never add ancestors and descendants."""
    d={k:s[k+"_ns"] for k in STAGES+("move","query")}
    parts={k:d[k] for k in PARTS if k in d}
    parts.update(chunk_other=d["chunks"]-d["simulation"]-d["tracking"],
                 level_other=d["levels"]-d["chunks"]-d["entities"]-d["blocks"],
                 children_other=d["children"]-d["levels"]-d["levelEvents"],
                 outer=s["wall_ns"]-d["move"]-d["query"]-d["children"]-d["serverEvents"]-d["save"])
    check(all(x>=0 for x in parts.values()) and sum(parts.values())==s["wall_ns"],"stage nesting")
    return {k:parts[k] for k in PARTS}


def write(out,name,rows,fields=None):
    with (out/(name+".csv")).open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=fields or list(rows[0]),lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def us(ns):
    return round(ns/1000,4)


def ranks(values):
    ordered=sorted(values)
    return dict(mean_us=us(fmean(ordered)),**{"p"+str(p)+"_us":us(ordered[ceil(p*len(ordered)/100)-1])
                                 for p in (50,95,99)},max_us=us(ordered[-1]))

def decode(raw,kind,f,order):
    result=[]
    prev_end=prev_cpu=0
    expect=timeline()*len(order)
    check(len(raw)==len(expect),"timeline length")
    for i,(r,(scene,t)) in enumerate(zip(raw,expect)):
        s=as_int(r)
        n,q,_,_,warm,_=SCENES[scene]
        check((s["tick"],s["path"],s["phase"],s["t"])==(60+i,order[i//host.BENCH],scene,t),"timeline")
        check(0<=s["crossed"]<=s["moved"]<=n and 0<=s["hits"]<=s["tests"]<=n*q
              and 0<=s["reused"]<=q,"counts")
        check(s["wall_ns"]>0 and s["begin_ns"]>=prev_end and prev_cpu<=s["cpu_start"]<=s["cpu_end"],"clock")
        prev_end=s["begin_ns"]+s["wall_ns"]
        prev_cpu=s["cpu_end"]
        check(s["heap_B"]>0 and min(s[k] for k in ("alloc_B","qin","qout","done","saves","setup_B","setup_ns"))>=0
              and (s["setup_ns"]>0)==(s["setup_B"]>0)==(t==-warm),"resources")
        check(s["route"] in ("HOST","INDEX","BATCH","DIRECT","DISABLED","GEOMETRY","MULTIPART","UNSUPPORTED_ENTITY"),
              "route")
        timed=kind!="light"
        if timed:
            counts=tuple(s[k+"_n"] for k in STAGES)
            check(counts==(1,3,3,3,3,s["entities_n"],s["entities_n"],6,2,s["saves"])
                  and s["entities_n"] in (1,2,3),"hook coverage")
            check(all(s[k+"_ns"]>=0 and (s[k+"_n"] or not s[k+"_ns"]) for k in STAGES)
                  and min(s["move_ns"],s["query_ns"])>=0,"duration")
            s["parts"]=exclusive(s)
            s["rest"]=s["wall_ns"]-s["query_ns"]
        else:
            check(all(s[k+suffix]==0 for k in STAGES for suffix in ("_n","_ns")) and
                  s["query_ns"]==s["move_ns"]==0,"unexpected probes")
        s.update(fork=f,kind=kind,position=i//host.BENCH)
        result.append(s)
    return result


def summary(block):
    a=block[0]
    n,q,*_=SCENES[a["phase"]]
    size=len(block)
    durations=[s["wall_ns"] for s in block]
    over=sum(t>50_000_000 for t in durations)
    cpu=sum(s["cpu_end"]-s["cpu_start"] for s in block)
    windows=groups(block,["fork","position"])
    span_cpu=sum(b[-1]["cpu_end"]-b[0]["cpu_start"] for _,b in windows)
    elapsed=sum(b[-1]["begin_ns"]-b[0]["begin_ns"] for _,b in windows)
    def avg(k):
        return fmean(s[k] for s in block)
    stats=dict(n=size,**ranks(durations),over50=over,over_pct=round(100*over/size,4),
               tick_cpu_us=us(cpu/size),span_cpu_us=us(span_cpu/size),
               spacing_us=us(elapsed/(size-len(windows))),alloc_B=round(avg("alloc_B"),2),
               peak_heap_B=max(s["heap_B"] for s in block),peak_in=max(s["qin"] for s in block),
               peak_out=max(s["qout"] for s in block),done=sum(s["done"] for s in block),
               saves=sum(s["saves"] for s in block),move_pct=round(100*avg("moved")/n,5),
               cross_pct=round(100*avg("crossed")/n,5),tests_per_slot=round(avg("tests")/q,5),
               hits_per_slot=round(avg("hits")/q,5),reused_pct=round(100*avg("reused")/q,5),
               routes=" ".join(f"{key}={count}" for key,count in sorted(Counter(s["route"] for s in block).items())))
    if a["kind"]=="detail":
        stats.update({k+"_us":us(fmean(s["parts"][k] for s in block)) for k in PARTS})
        stats.update({"rest_"+k:v for k,v in ranks([s["rest"] for s in block]).items()})
        stats["total_chunks_us"]=us(avg("chunks_ns"))
        stats["total_levels_us"]=us(avg("levels_ns"))
    else:
        stats.update({k+"_us":"" for k in PARTS})
        stats.update({"rest_"+k:"" for k in ranks(durations)})
        stats["total_chunks_us"]=stats["total_levels_us"]=""
    return stats


def aggregate(ticks):
    blocks=groups(ticks,["kind","phase","path","fork","position"])
    runs=[dict(kind=k,phase=m,path=p,fork=f,position=pos,**summary(b)) for (k,m,p,f,pos),b in blocks]
    totals=[dict(kind=k,phase=m,path=p,**summary(b)) for (k,m,p),b in groups(ticks,["kind","phase","path"])]
    check(len(totals)==18 and len(runs)==54,"scenario coverage")
    effects=[]
    for (k,m,f),b in groups(runs,["kind","phase","fork"]):
        by={x["path"]:x for x in b}
        for base,candidate in ("HI","HB","IB"):
            x,y=by[base],by[candidate]
            effects.append(dict(kind=k,phase=m,fork=f,base=base,candidate=candidate,
                                pos_base=x["position"],pos_candidate=y["position"],
                                **delta(x,y)))
    probe=[]
    for (m,p,f),b in groups(runs,["phase","path","fork"]):
        y,x=b
        check(y["kind"]=="detail" and x["kind"]=="light" and y["position"]==x["position"],"probe pair")
        probe.append(dict(phase=m,path=p,fork=f,position=x["position"],**delta(x,y)))
    return runs,totals,effects,probe


def delta(x,y):
    return dict(mean_pct=round(100*(y["mean_us"]/x["mean_us"]-1),4),
                **{k:round(y[k]-x[k],4) for k in ("mean_us","p50_us","p95_us","p99_us","over50",
                                                   "tick_cpu_us","span_cpu_us","alloc_B")})


def positions(runs):
    """Match by absolute script position across JVMs as a sensitivity check only."""
    for (kind,scene,pos),block in groups(runs,["kind","phase","position"]):
        by={r["path"]:r for r in block}
        check(set(by)==set(PATHS) and {x["fork"] for x in block}==set(range(3)) and len(block)==3,
              "unbalanced position")
        for base in ("H","I"):
            x,y=by[base],by["B"]
            yield dict(kind=kind,phase=scene,position=pos,base=base,base_fork=x["fork"],batch_fork=y["fork"],
                       base_us=x["mean_us"],batch_us=y["mean_us"],**delta(x,y))


def load(root):
    provenance(root)
    oracle=host.records(root/"verify.csv.gz")
    host.validate(oracle)
    v=decode(oracle,"verify",-1,"V")
    check(all(s["route"] not in ("INDEX","HOST") for s in v),"validation route")
    ticks=[]
    for f,order,k in host.JOBS:
        raw=host.records(root/f"{f}-{k}.csv.gz")
        host.match(raw,oracle,order)
        ticks.extend(decode(raw,k,f,order))
    return v,ticks

def windows(ticks):
    rows=[]
    for (k,f,p,scene),b in groups(ticks,["kind","fork","path","phase"]):
        check(len(b)%20==0 and [x["t"] for x in b]==list(range(len(b))),"incomplete window")
        streak=debt=0
        for start in range(0,len(b),20):
            w=b[start:start+20]
            wall=[s["wall_ns"] for s in w]
            streak=streak+1 if sum(wall)>1_000_000_000 else 0
            peak=debt
            for t in wall:
                debt=max(0,debt+t-50_000_000)
                peak=max(peak,debt)
            rows.append(dict(kind=k,fork=f,path=p,phase=scene,start=start,first_tick=w[0]["tick"],
                             mean_us=us(fmean(wall)),over50=sum(t>50_000_000 for t in wall),
                             streak=streak,peak_debt_us=us(peak),end_debt_us=us(debt),
                             qout=w[-1]["qout"],done=sum(s["done"] for s in w)))
    return rows


def detail(s):
    return dict(kind=s["kind"],fork=s["fork"],position=s["position"],phase=s["phase"],path=s["path"],
                tick=s["tick"],t=s["t"],wall_us=us(s["wall_ns"]),route=s["route"],
                passes=s["entities_n"] if s["kind"]=="detail" else "",saves=s["saves"],
                qout=s["qout"],alloc_B=s["alloc_B"],rest_us=us(s["rest"]) if "rest" in s else "",
                **{k+"_us":us(s["parts"][k]) if "parts" in s else "" for k in PARTS})


def audit(oracle):
    rows=[]
    for (scene,),b in groups(oracle,["phase"]):
        rows.append(dict(phase=scene,total=len(b),measured=sum(s["t"]>=0 for s in b),
                         old_rows=sum(s["t"]>=0 for s in b)+1,
                         slots=SCENES[scene][1]*len(b),calls=sum(s["tests"] for s in b),
                         hits=sum(s["hits"] for s in b),batch_ticks=sum(s["route"]=="BATCH" for s in b),
                         index_reuse=sum(s["reused"] for s in b)))
    return rows


def report(exp,out):
    oracle,full=load(exp/"runs")
    ticks=[s for s in full if s["t"]>=0]
    runs,totals,effects,probe=aggregate(ticks)
    first=[dict(**detail(s),setup_us=us(s["setup_ns"]),setup_B=s["setup_B"]) for s in full if s["t"]==-SCENES[s["phase"]][-2]]
    # One set of per-tick exclusive intervals for means, outliers and offline chart.
    rows=[detail(s) for s in ticks]
    events=[r for r in rows if r["wall_us"]>50_000 or r["saves"]]
    counts=[]
    for (k,f),b in groups(full,["kind","fork"]):
        changes=[str(s["tick"])+"="+str(s["entities_n"]) for i,s in enumerate(b)
                 if i==0 or s["entities_n"]!=b[i-1]["entities_n"]]
        counts.append(dict(kind=k,fork=f,order=host.ORDERS[f],ticks=len(b),measured=sum(s["t"]>=0 for s in b),
                           saved=sum(s["saves"] for s in b),entity_passes=" ".join(changes) if k=="detail" else "",
                           peak_queue=max(max(s["qin"],s["qout"]) for s in b),
                           completed=sum(s["done"] for s in b),last_queue=b[-1]["qout"]))
    strata=[]
    for (f,pos,p,n),b in groups([s for s in ticks if s["kind"]=="detail" and s["phase"]=="paced_small"],
                                ["fork","position","path","entities_n"]):
        strata.append(dict(fork=f,position=pos,path=p,passes=n,n=len(b),start=b[0]["tick"],end=b[-1]["tick"],
                           **ranks([s["rest"] for s in b]),query_us=us(fmean(s["query_ns"] for s in b)),
                           entities_us=us(fmean(s["entities_ns"] for s in b)),chunks_us=us(fmean(s["chunks_ns"] for s in b))))
    out.mkdir(exist_ok=True,parents=True)
    for name,block in dict(validation=audit(oracle),checks=counts,cold=first,ticks=rows,windows=windows(ticks),
                           runs=runs,summary=totals,pairs=effects,positions=list(positions(runs)),
                           probe=probe,strata=strata).items():
        write(out,name,block)
    write(out,"slow",events,list(rows[0]))
    # Compact columns keep the standalone viewer independent of any web service.
    columns=["kind","fork","phase","path","tick","t","wall_us","passes","saves"]+[k+"_us" for k in PARTS]
    data=dict(parts=PARTS,columns=columns,rows=[[row[k] for k in columns] for row in rows])
    source=Path(__file__).with_name("pace47_view.html").read_text(encoding="utf8")
    payload=json.dumps(data,separators=(",",":")).replace("<","\\u003c")
    (out/"budget.html").write_text(source.replace("__DATA__",payload),encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",type=Path)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    report(args.experiment,args.output)
