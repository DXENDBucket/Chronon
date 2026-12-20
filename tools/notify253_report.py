"""Matched triples of complete intervals with real publish, independent timeout or untouched scheduling."""
from collections import defaultdict
import json
from unittest.mock import patch
import notify253_runs as d
from quiet247_report import r,check,one,write,cli,pairs,differences


def buckets(tables,j,result):
    loop=result[1]
    for index in range(-1,6):
        samples=loop if index<0 else loop[index*128:index*128+128]
        def mean(key):
            return sum(v[key] for v in samples)/len(samples)/1000
        idle=mean("idle")+mean("yield_ns")
        tick=mean("body")+mean("engine")
        pace=mean("pace_ns")-idle
        other=mean("span")-mean("pace_ns")-tick
        check(min(pace,other)>=0,"interval partition")
        tables["split"].append(dict(job=j,stage=index,tick_us=tick,pace_us=pace,other_us=other,
            active_us=mean("span")-idle,idle_us=idle,wall_us=mean("span"),
            unload_us=mean("unload_ns"),task_us=mean("task_ns"),save_us=mean("save_ns"),
            main_tasks=sum(v["task_n"] for v in samples),chunk_hits=sum(v["chunk_hits"] for v in samples),
            send_B=sum(v["byte_out"] for v in samples)))


def tails(tables,path,j,result):
    loop=result[1]
    active=lambda t:t["span"]-t["idle"]-t["yield_ns"]
    # First circuit after leaving home, and the same seven destinations one circuit later.
    # Use a lower bound on the intersection, with no assumption of nesting or causal direction.
    from handoff246_report import read
    cmds=[t for t in read(path/(j+"-pace233.csv.gz")) if t["ns"]]
    for i in range(7):
        check(cmds[i]["x"]==cmds[i+8]["x"],"destination")
        for visit in (0,1):
            cmd=cmds[i+8*visit]
            t=loop[cmd["step"]]
            check(t["step"]==cmd["step"]+1,"interval")
            player=t["player_ns"]
            park=t["park_ns"]-t["idle"]
            check(0<=park<=active(t) and 0<=player<=t["span"],"park bound")
            tables["visit"].append(dict(job=j,circuit=visit+1,command=cmd["step"],target=cmd["x"],
                step=t["step"],active=active(t),player=player,park=park,
                shared_min=max(0,player+park-t["span"]),shared_max=min(player,park),
                unload=t["unload_ns"],pace=t["pace_ns"]-t["idle"]-t["yield_ns"]))
    for rank,v in enumerate(sorted(loop,key=active,reverse=True)[:8],1):
        tables["worst"].append(dict(job=j,rank=rank,step=v["step"],stage=(v["step"]-1)//128,
            active=active(v),tick=v["body"]+v["engine"],pace=v["pace_ns"]-v["idle"]-v["yield_ns"],
            **{k:v[k] for k in ("cpu","cycles","alloc","unload_ns","send_ns","save_ns","task_ns","chunk_hits")}))
    import gzip,csv
    with gzip.open(path/(j+"-tail247.csv.gz"),"rt",encoding="ascii") as f:
        rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(f)]
    for mb in (1,10,50):
        seen=[r["tail"] for r in rows if r["alloc"]>=mb*1_000_000]
        tables["recovery"].append(dict(job=j,threshold_MB=mb,n=len(seen),last=max(seen,default=0),
            alloc_B=sum(v["alloc"] for v in rows),elapsed_ns=sum(v["span"] for v in rows)))


def contrasts(tables,order):
    rows={(v["job"],v["scene"]):v for v in tables["pressure"]}
    rows.update({(v["job"],"all"):v for v in tables["timing"]
                  if v["scope"]=="loop" and v["scene"]==v["part"]=="all"})
    for i in range(3):
        ids=[str(i)+"BRM",str(i)+"ARM",str(i+3)+"ARM"]
        triple=[j for j in order if j in ids]
        check(set(ids[:2])<=set(triple),"incomplete primary pair")
        for scene in ["all"]+["w"+str(k) for k in range(6)]:
            vanilla,signal=[rows[j,scene] for j in ids[:2]]
            comparisons=[(vanilla,signal,"B_to_A")]
            if ids[2] in triple:
                timer=rows[ids[2],scene]
                comparisons.extend([(vanilla,timer,"B_to_T"),(timer,signal,"T_to_A")])
            for a,b,label in comparisons:
                check(a["n"]==b["n"] and a["checks"]==b["checks"],"paired work")
                tables["contrast"].append(dict(block=i,order="".join("BAT"[ids.index(j)] for j in triple),
                    scene=scene,contrast=label,ref=a["mean_us"],candidate=b["mean_us"],
                    pct=(b["mean_us"]/a["mean_us"]-1)*100,
                    **{k:b[k]-a[k] for k in "mean_us p50_us p95_us p99_us over50 alloc_B cpu_us".split()}))


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    # Drop no recorded job. In particular do not silently interpret a rejected timer as zero.
    manifest=r.prev.f.old.manifest
    active=list(json.loads((path/"manifest.json").read_text(encoding="utf8"))["clients"])
    check(active==[j for j in d.JOBS if j in active] and
          all(j in active for j in d.JOBS if int(j[0])<3),"primary schedule")
    def completed(path,names):
        meta=manifest(path,names)
        check(meta["jobs"]==d.JOBS,"original plan")
        return dict(meta,jobs=active)
    files=r.names(active,d.people)
    for j in active:
        files.remove(j+"-cover.csv.gz")
        files+=[j+"-pace233.csv.gz",j+"-mode.txt",j+"-tail247.csv.gz",j+"-clock.txt"]
    with patch.object(r.prev.f.old,"manifest",completed):
        r.metadata(path,files,active,d.sources(),d.people)
    tables["stock"].append(r.prev.old.seed(path))
    for j in active:
        check((path/(j+"-clock.txt")).read_text(encoding="ascii").strip()==
              "CLOCK "+str(int(j[0])>=3).lower(),"wrong arm")
        result=one(tables,path,j)
        buckets(tables,j,result)
        tails(tables,path,j,result)
    ab=[j for j in d.JOBS if int(j[0])<3]
    pairs(tables,ab)
    differences(tables,path,ab,cover=False)
    for timer in active:
        if int(timer[0])>=3:
            differences(tables,path,[timer,str(int(timer[0])-3)+"ARM"],cover=False)
    contrasts(tables,active)
    write(tables,out)


if __name__=="__main__":cli(report)
