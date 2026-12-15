"""Check paired adversarial trials, exact certificates, and all random draws using stdlib only."""
import argparse
import csv
import gzip
import json
import math
import statistics as st
from bisect import bisect_right
from collections import defaultdict
from itertools import accumulate
from pathlib import Path

from adversary import COST, costs, payoffs
from challenge import FLAGS, digest, prepare, sources
from switch_model import charge

PATHS = ["SCAN", "BITMAP", "EAGER", "WAIT14", "MIX", "MIRROR"]
FIELDS = "fork,rep,scene,t,k,pos,path,threshold,was,event,ns,migration,cpu,alloc,calls,completed,cancelled,maintenance,hash"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def draws(seed, cdf):
    # java.util.Random.nextInt(10^9), including the rejection step.
    mul = 0x5DEECE66D
    state = seed ^ mul
    while True:
        state = (state * mul + 11) & ((1 << 48)-1)
        ticket = state >> 17
        if ticket < 2_000_000_000:
            yield 1 + bisect_right(cdf, ticket % 1_000_000_000)


def read(folder, words, weights):
    meta = json.loads((folder/"manifest.json").read_text())
    require(meta["sources"] == sources() and meta["flags"] == FLAGS, "source or configuration drift")
    require(set(meta["files"]) == {"inputs.json"} | {f"run{i}.{ext}" for i in range(6) for ext in ("csv.gz","log")}, "files")
    for name, sha in meta["files"].items():
        require(digest(folder/name) == sha, name)
    require(list(words.items()) == list(json.loads((folder/"inputs.json").read_text()).items()), "input order")
    cdf = list(accumulate(weights.get(i,0) for i in range(1,258)))
    checks, snapshots = {}, set()
    trials = defaultdict(list)
    for fork in range(6):
        logs = (folder/f"run{fork}.log").read_text().splitlines()
        snapshots.update(logs[1::2])
        require(len(logs)==44 and logs[0].startswith("scene=6 rep=-2 ") and logs[2].startswith("scene=3 rep=-1 "), logs)
        with gzip.open(folder/f"run{fork}.csv.gz", "rt", newline="") as stream:
            rows = csv.reader(stream)
            require(next(rows) == FIELDS.split(","), "header")
            for rep in range(2):
                for j in range(10):
                    scene = (3*fork + (j if (fork+rep)%2==0 else -1-j))%10
                    name = list(words)[scene]
                    require(logs[4+2*(10*rep+j)].startswith(f"scene={scene} rep={rep} "), "order")
                    gen = draws(20261218+fork*1000+rep*100+scene, cdf)
                    streak = threshold = 0
                    old = [0,1,0,0,0,0]
                    for t, letter in enumerate(words[name]):
                        sparse = int(letter=="S")
                        streak = streak+1 if sparse else 0
                        if streak==1:
                            threshold = next(gen)
                        k = 100 if sparse else 10000
                        mode = (0,1,sparse,int(streak>=14),int(0<threshold<=streak),sparse)
                        for pos in range(6):
                            i = (t+fork+3*rep+(pos if fork%2==0 else -pos))%6
                            row = next(rows)
                            # Neither controller has a threshold before the first sparse segment.
                            limit = (14 if i==3 and threshold else threshold if i==4 else 0)
                            prefix = (fork,rep,scene,t,k,pos,PATHS[i],limit,old[i],mode[i])
                            require(row[:10] == list(map(str,prefix)), (row,prefix))
                            ns,migration,cpu,alloc,calls,done,cancelled,extra,checksum = map(int,row[10:])
                            changed = old[i]!=mode[i]
                            rebuild = changed and i!=5
                            expected = (464 if mode[i] else 480) if rebuild else 32 if i==5 and not mode[i] else 0
                            require((calls,done,cancelled,extra)==(k+32,12,4,expected),row)
                            require(0<=migration<=ns and (rebuild or migration==0) and min(cpu,alloc)>=0,row)
                            require(checks.setdefault((t%128,k),checksum)==checksum,row)
                            trials[name,PATHS[i]].append((ns,cpu,alloc,changed,mode[i],migration))
                        old=mode
            require(next(rows,None) is None,"trailing data")
    require(len(snapshots)==1 and snapshots.pop().startswith("state="), "final state")
    return trials


def write(folder, name, fields, rows):
    with (folder/name).open("w",newline="") as f:
        writer = csv.writer(f,lineterminator="\n")
        writer.writerow(fields.split())
        writer.writerows(rows)


def report(folder, output):
    frontier, words, weights = prepare()
    trials = read(folder, words, weights)
    output.mkdir(parents=True,exist_ok=True)
    summary, samples = [], []
    for name,word in words.items():
        bits = [int(x=="D") for x in word]
        ratios = payoffs(word)
        offline = costs(word,14)[1]
        forecast = {"SCAN":ratios[-1], "EAGER":ratios[0], "WAIT14":ratios[13],
                    "MIX":sum(w*ratios[n-1] for n,w in weights.items())/10**9,
                    "BITMAP":charge(bits,[1]*512,**COST)/offline}
        means = {p:st.fmean(x[0] for x in trials[name,p]) for p in PATHS}
        best = min(means,key=means.get)
        fixed = min(means[p] for p in PATHS[:2])
        for path in PATHS:
            group = trials[name,path]
            require(len(group)==6144, "paired samples")
            forks = []
            for i in range(6):
                forks.append(st.fmean(x[0] for x in group[i*1024:i*1024+1024]))
            predicted = forecast.get(path)
            realized = []
            for r in range(12):
                tick,cpu,alloc,switches,states,migration = zip(*group[r*512:(r+1)*512])
                realized.append(charge(bits,states,**COST)/offline if path!="MIRROR" else None)
                samples.append([name,path,r//2,r%2,sum(tick),sorted(tick)[506],sum(switches),
                                sum(states),sum(cpu),sum(alloc),sum(migration),realized[-1]])
            wall,cpu,alloc,switches,states,migration = zip(*group)
            times=sorted(wall)
            wins=sum(a<st.fmean(x[0] for x in trials[name,"SCAN"][i*1024:i*1024+1024]) for i,a in enumerate(forks))
            summary.append([name,path,len(group),round(means[path],2),
                            *(times[math.ceil(q*len(times)/100)-1] for q in (50,95,99)),max(wall),
                            sum(x>50_000_000 for x in wall)/len(wall),round(st.fmean(cpu),2),round(st.fmean(alloc),3),
                            round(sum(switches)/12,3),round(st.fmean(migration),2),wins,best,
                            round(means[path]/fixed,6),round(means[path]/means[best],6),
                            round(float(predicted),8) if predicted else None,
                            round(st.fmean(realized),8) if predicted else None,
                            *(round(x,2) for x in forks)])
    write(output,"summary.csv","scene path samples mean_ns p50_ns p95_ns p99_ns max_ns over50ms_fraction cpu_ns alloc_bytes switches_per_run migration_ns wins_vs_scan fastest vs_fixed vs_fastest model_expected model_sampled f0 f1 f2 f3 f4 f5",summary)
    write(output,"runs.csv","scene path fork rep total_ns p99_ns switches event_ticks cpu_ns alloc_bytes migration_ns model_ratio",samples)
    # Check whether the ranking depends on any single JVM. Recompute denominators too.
    sensitivity = []
    for omit in [-1, *range(6)]:
        means = {(r[0],r[1]):st.fmean(x for i,x in enumerate(r[-6:]) if i!=omit) for r in summary}
        for path in PATHS:
            ratios = {name:means[name,path]/min(means[name,p] for p in PATHS) for name in words}
            worst = max(ratios,key=ratios.get)
            sensitivity.append(["none" if omit<0 else omit,path,worst,round(ratios[worst],6)])
    write(output,"sensitivity.csv","omitted_fork path worst_scene worst_vs_fastest",sensitivity)
    write(output,"frontier.csv","threshold worst_ratio online_ns offline_ns witness",
          ([n,float(v),*costs(w,n),w] for n,(v,w,_) in frontier.items()))
    print(sum(len(group) for group in trials.values()),"samples checked")
    template=Path(__file__).with_name("challenge_view.html").read_text(encoding="utf8")
    payload=dict(words=words,weights=weights,rows=summary,curve=[float(x[0]) for x in frontier.values()])
    (output/"challenge.html").write_text(template.replace("__DATA__",json.dumps(payload)),encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    report(args.results,args.output or args.results.parent)
