"""Offline validation of both tickServer and embedded scheduling time for experiment 13."""
import argparse
import csv
import gzip
import io
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import fmean, median

from deadlines import SCENES, COUNTS, PATHS, FLAGS, PROPS, sources, digest, plan, words, reference, validate
import wheel

PHASES = ("run", "tail", "combined")
FIELDS = ("logic", "wall", "cpu", "alloc", "heap", "qin", "qout", "maintenance", "migration")
METRICS = ("samples logic_mean logic_p50 logic_p95 logic_p99 logic_max wall_mean wall_p50 wall_p95 "
           "wall_p99 wall_max over50_fraction over1_fraction cpu_mean alloc_mean heap_max qin_max "
           "qout_max maintenance_mean migration_mean").split()


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def load(folder, compact=False):
    data = json.loads((folder/"manifest.json").read_text())
    require(data["sources"] == (wheel.sources() if compact else sources()) and data["flags"] == FLAGS and data["properties"] == PROPS,
            "sources or settings changed")
    files={f"server{i}.csv.gz" for i in range(3)}
    if not compact:
        files.add("reference.csv.gz")
    require(set(data["files"]) == files, "files")
    for name, sha in data["files"].items():
        require(digest(folder/name) == sha, name)
    baseline=(wheel.FIRST if compact else folder)/"reference.csv.gz"
    if compact:
        require(digest(baseline)==data["reference"], "reference changed")
    ref = reference(gzip.decompress(baseline.read_bytes()))
    traces = words()
    require(len(ref)==len(SCENES)*len(COUNTS)*710, "reference size")
    for s, word in enumerate(traces):
        require(len(word)==512 and word.count("S")==word.count("D")==256, "workload")
        for n in COUNTS:
            live = 0
            for t in range(710):
                r = ref[s,n,t]
                dense = 128<=t<640 and word[t-128]=="D"
                writes = 20 if t<128 else 0 if t>=640 else 10020 if dense else 120
                timers = 0 if t>=640 else 16 + (n if dense else 0)
                live += r["starts"]-r["cancelled"]-r["done"]
                require(r["writes"]==writes and r["starts"]+r["renewals"]==timers and
                        live==r["pending"] and live>=0 and (live>0)==(r["next"]>=0),r)
            require(live==0,"deferred work")
    groups = defaultdict(list)
    for fork in range(3):
        raw = gzip.decompress((folder/f"server{fork}.csv.gz").read_bytes())
        validate(raw,fork,ref)
        order = plan(fork)
        for row in csv.DictReader(io.StringIO(raw.decode())):
            block,t = int(row["block"]),int(row["step"])
            scene,n,p = order[block]
            word = traces[scene]
            event = (compact and p==1) or (p!=0 and t>=128 and word[min(t-128,511)]=="S")
            require(int(row["event"])==int(event) and min(int(row[k]) for k in FIELDS)>=0, row)
            if block<3 or t<128:
                continue
            phase = "run" if t<640 else "tail"
            groups[scene,n,p,fork,phase].append(tuple(int(row[k]) for k in FIELDS))
    return ref,groups


def stats(rows):
    logic,wall,cpu,alloc,heap,qin,qout,maintenance,migration = zip(*rows)
    result=[len(wall)]
    for ns in (logic,wall):
        sorted_ns=sorted(ns)
        result.extend([round(fmean(ns),2), *(sorted_ns[math.ceil(len(ns)*q/100)-1] for q in (50,95,99,100))])
    return [*result, *(round(sum(t>budget for t in wall)/len(wall),7) for budget in (50_000_000,1_000_000)),
            round(fmean(cpu),2),round(fmean(alloc),2),max(heap),max(qin),max(qout),
            round(fmean(maintenance),2),round(fmean(migration),2)]


def write(out, name, fields, rows):
    with (out/name).open("w",newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)


def trial(folder, out, compact):
    ref,groups=load(folder,compact)
    paths=["SCAN","WHEEL","MIRROR"] if compact else PATHS
    prefix="wheel-" if compact else ""
    out.mkdir(parents=True,exist_ok=True)
    runs,summary,work=[],[],[]
    for s,name in enumerate(SCENES):
        for n in COUNTS:
            for phase in PHASES:
                start,end = (128,640) if phase=="run" else (640,710) if phase=="tail" else (128,710)
                rr=[ref[s,n,t] for t in range(start,end)]
                work.append([name,n,phase,*(sum(r[k] for r in rr) for k in
                             ("writes","starts","renewals","done","cancelled","calls")),
                             max(r["pending"] for r in rr),rr[-1]["pending"]])
                per_path=[]
                for p,path in enumerate(paths):
                    pooled=[]
                    per_path.append([])
                    for f in range(3):
                        rows=groups[s,n,p,f,"run"]+groups[s,n,p,f,"tail"] if phase=="combined" else groups[s,n,p,f,phase]
                        require(len(rows)==end-start, (s,n,p,f,phase))
                        pooled.extend(rows)
                        measured=stats(rows)
                        per_path[-1].append(dict(zip(METRICS,measured,strict=True)))
                        runs.append([name,n,phase,path,f,*measured])
                    summary.append([name,n,phase,path,*stats(pooled)])
                for p in range(3):
                    row=summary[-3+p]
                    for metric in ("logic_mean","wall_mean","wall_p99"):
                        for other in range(3):
                            row.append(sum(a[metric]<b[metric] for a,b in zip(per_path[p],per_path[other])))
    common=["scene","extra","phase","path"]
    wins=[f"{k}_wins_vs_{p}" for k in ("logic_mean","wall_mean","wall_p99") for p in paths]
    write(out,prefix+"summary.csv",[*common,*METRICS,*wins],summary)
    write(out,prefix+"forks.csv",[*common,"fork",*METRICS],runs)
    traces=words()
    split=[]
    for p,path in enumerate(paths):
        for f in range(3):
            buckets={"S":[],"D":[]}
            for s,word in enumerate(traces):
                for n in COUNTS:
                    for kind,row in zip(word,groups[s,n,p,f,"run"],strict=True):
                        buckets[kind].append(row)
            for kind,rows in buckets.items():
                require(len(rows)==len(SCENES)*len(COUNTS)*256, "unbalanced input")
                split.append([path,f,kind,sum(r[1]>=100_000 for r in rows),*stats(rows)])
    write(out,prefix+"density.csv",["path","fork","input","wall_ge_100us",*METRICS],split)
    if not compact:
        write(out,"work.csv","scene extra phase writes starts renewals done cancelled calls pending_peak pending_end".split(),work)
    fields=common+METRICS+wins
    print(sum(len(plan(f))*710 for f in range(3)), "server ticks verified,", len(summary),"summary rows")
    samples={(scene,n,path,f):dict(zip(METRICS,row,strict=True))
             for scene,n,phase,path,f,*row in runs if phase=="run"}
    return [dict(zip(fields,r,strict=True)) for r in summary],work,samples


def sensitivity(out, first, second):
    # Keep launches paired, then stress the comparison with unpaired extrema.
    cells=[(scene,n) for scene in SCENES for n in COUNTS]
    rows=[]
    for trial_id, data, path in ((1,first,"MIRROR"),(2,second,"WHEEL")):
        for f in range(3):
            pairs=[(data[s,n,"SCAN",f],data[s,n,path,f]) for s,n in cells]
            rows.append([trial_id,f,path,
                         *(median(pair[i][k] for pair in pairs)
                           for i in (0,1) for k in ("wall_mean","logic_mean")),
                         round(median(a["wall_mean"]/b["wall_mean"] for a,b in pairs),4),
                         *(sum(b[k]<a[k] for a,b in pairs) for k in ("wall_mean","wall_p99"))])
    write(out,"sensitivity.csv",
          ("trial fork path scan_wall_median scan_logic_median candidate_wall_median "
           "candidate_logic_median median_scan_over_candidate mean_wins p99_wins").split(),rows)
    extremes=[]
    for s,n in cells:
        best=min(d[s,n,"SCAN",f]["wall_mean"] for d in (first,second) for f in range(3))
        worst=max(second[s,n,"WHEEL",f]["wall_mean"] for f in range(3))
        extremes.append([s,n,best,worst,int(worst<best)])
    write(out,"extremes.csv",["scene","extra","min_scan_mean","max_wheel_mean","wheel_faster"],extremes)


def report(folder, out, second):
    table,work,first=trial(folder,out,False)
    tables=[table]
    if second:
        other,control,second_runs=trial(second,out,True)
        require(control==work,"different commands")
        sensitivity(out,first,second_runs)
        tables.append(other)
    template=Path(__file__).with_name("deadline_view.html").read_text(encoding="utf8")
    (out/"deadlines.html").write_text(template.replace("__DATA__",json.dumps(dict(tables=tables,work=work),separators=(",",":"))),
                                      encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--wheel",type=Path)
    args=parser.parse_args()
    report(args.results,args.output or args.results.parent,args.wheel)
