"""Run or verify the standalone scheduler replay for experiment 06."""
import argparse
from collections import defaultdict
import csv
import gzip
from itertools import product
import json
import math
import os
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile

from lab import BIN, ROOT, digest

JAR = ROOT/"dist/chronon-neoforge-1.21.1-0.1.0-alpha.3.jar"
SOURCE = ROOT/"experiments/06/WakeOrder.java"
FLAGS = ["-Xms512m","-Xmx512m","-XX:+UseG1GC"]


def run(out):
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([BIN/"javac","-proc:none","-cp",JAR,"-d",tmp,SOURCE],check=True)
        meta = dict(library=digest(JAR),source=digest(SOURCE),jvm=FLAGS,
                    os=platform.platform(),cpu=platform.processor(),
                    java=subprocess.check_output([BIN/"java","-version"],stderr=subprocess.STDOUT,text=True))
        (out/"environment.json").write_text(json.dumps(meta,indent=2))
        for fork in range(1,4):
            cmd = [BIN/"java",*FLAGS,"-cp",os.pathsep.join((tmp,str(JAR))),"WakeOrder",str(fork)]
            data = subprocess.check_output(cmd)
            (out/f"fork-{fork}.csv.gz").write_bytes(gzip.compress(data,mtime=0))


def verify(out):
    meta = json.loads((out/"environment.json").read_text())
    if digest(JAR)!=meta["library"] or digest(SOURCE)!=meta["source"]:
        raise ValueError("changed release or replay")
    groups = defaultdict(list)
    for fork in range(1,4):
        expected = set(product((1000,10000,100000),("sorted","reverse","shuffle"),("heap","bucket"),range(24)))
        with gzip.open(out/f"fork-{fork}.csv.gz","rt") as raw:
            for r in csv.DictReader(raw):
                key = int(r["n"]),r["order"],r["mode"]
                expected.remove((*key,int(r["sample"])))
                if int(r["fork"])!=fork or min(int(r[k]) for k in
                        ("wake_ns","dispatch_ns","finish_ns","cpu_ns","allocated_B"))<0:
                    raise ValueError("invalid sample")
                groups[key].append(r)
        if expected:
            raise ValueError("missing samples")
    with (out/"summary.csv").open("w",newline="") as file:
        w = csv.writer(file)
        w.writerow("n,order,mode,heap_inserts,stage,samples,mean_us,p50_us,p95_us,p99_us,max_us,over50_pct".split(","))
        for key,rows in sorted(groups.items()):
            inserts, = set(int(r["heap_inserts"]) for r in rows)
            for stage in ("wake","dispatch","inject","finish","cpu"):
                times = sorted((int(r["wake_ns"])+int(r["dispatch_ns"]) if stage=="inject"
                                else int(r[stage+"_ns"]))/1000 for r in rows)
                metrics = [statistics.fmean(times),*[times[math.ceil(p*len(times))-1] for p in (.5,.95,.99)],
                           max(times),100*sum(t>50000 for t in times)/len(times)]
                w.writerow([*key,inserts,stage,len(rows),*[round(v,4) for v in metrics]])
    print("3 forks, 648 paired dispatches, all callbacks in registration order")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--run",action="store_true")
    args=parser.parse_args()
    if args.run:
        run(args.out)
    verify(args.out)
