"""Check migrated host vs round 01, then compare every batch against the host."""
import argparse
import csv
import gzip
import json
import math
from pathlib import Path
from statistics import fmean

from lab import ROOT


def read(path):
    with gzip.open(path, "rt", encoding="utf8") as f:
        return list(csv.DictReader(f))


def key(r):
    return r["phase"], int(r["t"])


def verify_host(folder):
    old = read(ROOT/"experiments/01/results/latency/1-index.csv.gz")
    fields = "moved crossed tested returned hash reused".split()
    reference = {key(r): tuple(r[c] for c in fields) for r in old}
    runs = json.loads((folder/"environment.json").read_text())["orders"].split()
    host = {}
    for pair, order in enumerate(runs, 1):
        for mode in order.split(","):
            path = folder/f"{pair}-{mode}.csv.gz"
            for r in read(path):
                k = key(r)
                if reference[k] != tuple(r[c] for c in fields):
                    raise ValueError((path,k,"round 01 mismatch"))
                if k[1] >= 0:
                    host[k] = (int(r["moved"]),int(r["q"])-int(r["reused"]))
    print("Round 01 fingerprints and reuse match,", len(host), "measured host ticks per run")
    return host


def summarize(folder, host):
    groups = {}
    seen = {}
    q = {"spread_low":1024, "spread_high":1024, "dense_low":1024, "dense_high":1024,
         "few_queries":64, "many_queries":4096}
    for fork in range(1,4):
        ticks = set()
        for r in read(folder/f"{fork}.csv.gz"):
            k = key(r)
            if int(r["fork"])!=fork or int(r["q"])!=q[k[0]] or k in ticks:
                raise ValueError(("fork or phase",fork,k))
            ticks.add(k)
            item = int(r["moved"]),int(r["dirty"]),int(r["hash"])
            if item != seen.setdefault(k,item):
                raise ValueError(("divergent replay",fork,k))
            if k in host and item[:2] != host[k]:
                raise ValueError(("host movement/invalidation mismatch",fork,k))
            for group in (str(fork),"all"):
                groups.setdefault((k[0],group),[]).append(r)
        if ticks != {(phase,t) for phase in q for t in range(240)} or not host.keys() <= ticks:
            raise ValueError("missing or unexpected phase samples")
    print("3 JVMs x",len(seen),"paired replays, matching host movement and invalidations")
    output=[]
    for (phase,fork),rows in groups.items():
        for part in ("flush","total"):
            for mode in ("java","rust"):
                times=sorted(int(row[f"{mode}_{part}_ns"])/1000 for row in rows)
                pct=[times[math.ceil(p*len(times))-1] for p in (.5,.95,.99)]
                output.append([phase,fork,part,mode,len(rows),round(fmean(times),5),*pct,
                               round(100*sum(t>50000 for t in times)/len(times),5)])
    with (folder/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("phase,fork,part,mode,samples,mean_us,p50_us,p95_us,p99_us,over50_pct".split(","))
        w.writerows(output)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("host",type=Path)
    parser.add_argument("kernel",type=Path)
    parser.add_argument("--capture",type=Path,help="directory of raw Gradle replay CSVs")
    args=parser.parse_args()
    host=verify_host(args.host)
    if args.capture:
        args.kernel.mkdir(parents=True,exist_ok=False)
        for i in range(1,4):
            data=(args.capture/f"{i}.csv").read_bytes()
            (args.kernel/f"{i}.csv.gz").write_bytes(gzip.compress(data,mtime=0))
    summarize(args.kernel,host)
