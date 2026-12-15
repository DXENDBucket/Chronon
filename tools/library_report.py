"""Validate paired results and summarize the library call, not full tick time."""
import csv
from collections import defaultdict
import gzip
import json
import math
from pathlib import Path
import statistics
import sys
import hashlib
import zipfile
from lab import ROOT, manifest, digest


def read(file):
    with gzip.open(file,"rt") as handle:
        return list(csv.DictReader(handle))


def verify_sources(folder, meta):
    if folder.resolve() in (ROOT/"experiments/04/results", ROOT/"experiments/05/results",
                             ROOT/"experiments/05/spatial-regression", ROOT/"experiments/06/results",
                             ROOT/"experiments/07/results", ROOT/"experiments/08/results"):
        with zipfile.ZipFile(folder.parent/"sources.zip") as z:
            for path, hashes in meta["sources"].items():
                for name,sha in hashes.items():
                    if hashlib.sha256(z.read(f"{path}/src/{name}")).hexdigest()!=sha:
                        raise ValueError("archived source changed: "+name)
            for path, sha in meta.get("scripts",{}).items():
                if hashlib.sha256(z.read(path)).hexdigest()!=sha:
                    raise ValueError("archived launcher changed: "+path)
    else:
        for path, hashes in meta["sources"].items():
            if manifest(ROOT/path/"src")!=hashes:
                raise ValueError("source changed: "+path)
        for path, sha in meta.get("scripts",{}).items():
            if digest(ROOT/path)!=sha:
                raise ValueError("changed launcher or build "+path)


def report(folder):
    meta=json.loads((folder/"environment.json").read_text())
    verify_sources(folder,meta)
    if meta["world"]!=digest(ROOT/"experiments/01/results/snapshot.zip"):
        raise ValueError("different snapshot")
    ref={(r["phase"],int(r["t"])):r for r in read(ROOT/"experiments/01/results/latency/1-base.csv.gz")}
    phases=("spread_low","spread_high","dense_low","dense_high")
    expected={(p,t) for p in phases for t in range(240)}
    groups=defaultdict(list)
    traces={}
    for pair in range(1,4):
        seen=set()
        for row in read(folder/f"pair-{pair}.csv.gz"):
            key=(row["phase"],int(row["t"]))
            if key in seen or key not in expected or row["direct_first"]!=str((pair+key[1])%2==0).lower():
                raise ValueError((pair,key,"plan"))
            seen.add(key)
            if any(row[k]!=ref[key][k] for k in ("moved","tested","returned")):
                raise ValueError((pair,key,"reference mismatch"))
            if traces.setdefault(key,row["trace"])!=row["trace"]:
                raise ValueError((pair,key,"filter trace"))
            for k in (str(pair),"all"):
                groups[key[0],k].append(row)
        if seen!=expected:
            raise ValueError((pair,"missing samples"))
    with (folder/"summary.csv").open("w",newline="") as file:
        w=csv.writer(file)
        w.writerow("phase,pair,mode,samples,mean_us,p50_us,p95_us,p99_us,max_us,alloc_B,over50_pct,compile_us".split(","))
        for (phase,pair),rows in groups.items():
            for mode in ("direct","batch"):
                values=sorted(int(r[mode+"_ns"])/1000 for r in rows)
                stats=[statistics.fmean(values),*[values[math.ceil(len(values)*p)-1] for p in (.5,.95,.99)],max(values)]
                alloc=statistics.fmean(int(r[mode+"_B"]) for r in rows)
                setup=statistics.median(int(r["compile_ns"]) for r in rows if r["t"]=="0")/1000
                w.writerow([phase,pair,mode,len(rows),*[round(v,4) for v in stats],
                            round(alloc,2),100*sum(t>50000 for t in values)/len(rows),setup])
    print("2880 paired calls match reference counts and consumer traces")


if __name__=="__main__":
    report(Path(sys.argv[1]))
