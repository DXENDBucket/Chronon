"""Compile a private scheduler overlay in a temporary directory, never the release jar."""
import argparse
import csv
from collections import defaultdict
import gzip
import hashlib
import zipfile
import json
import math
from pathlib import Path
import platform
import statistics
import subprocess
import tempfile

from density import RATES
from lab import BIN, ROOT, digest
from library_report import read

LAB = ROOT/"experiments/08"
CLOCK = ROOT/"chronon-scheduler/src/main/java/dev/chronon/api/schedule/TickScheduler.java"
PRESS = ROOT/"examples/press-mod/src/main/java/example/press/TimedPress.java"
TEST = ROOT/"chronon-validation/src/main/java/SchedulerTest.java"
PATCH = LAB/"scan.patch"
REPLAY = LAB/"ScanReplay.java"
FLAGS = ["-Xms512m","-Xmx512m","-XX:+UseG1GC"]
ORDERS = ("bsa","bas","sba","sab","abs","asb")
MODES = ("BITMAP","SCAN","AUTO")


def sources():
    return {p.relative_to(ROOT).as_posix():digest(p) for p in (CLOCK,PRESS,TEST,PATCH,REPLAY)}


def run(folder,percent):
    folder.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        clock=Path(tmp)/CLOCK.name
        clock.write_bytes(CLOCK.read_bytes())
        subprocess.run(["git","apply","--whitespace=nowarn",PATCH],cwd=tmp,check=True)
        if percent!=1:
            condition="readyIndex.count * 100L >= readyIndex.used"
            source=clock.read_text()
            if source.count(condition)!=1:
                raise ValueError("threshold condition changed")
            clock.write_text(source.replace(condition,
                f"readyIndex.count * 100L >= {percent}L * readyIndex.used"),newline="\n")
        subprocess.run([BIN/"javac","-proc:none","-encoding","UTF-8","-d",tmp,clock,PRESS,TEST,REPLAY],check=True)
        check=subprocess.check_output([BIN/"java",*FLAGS,"-cp",tmp,"SchedulerTest"],text=True)
        print(check)
        meta=dict(sources=sources(),overlay=digest(clock),percent=percent,tests=check,jvm=FLAGS,os=platform.platform(),
                  cpu=platform.processor(),java=subprocess.check_output([BIN/"java","-version"],
                  stderr=subprocess.STDOUT,text=True))
        (folder/"environment.json").write_text(json.dumps(meta,indent=2))
        for i in range(1,4 if percent==1 else 7):
            data=subprocess.check_output([BIN/"java",*FLAGS,"-cp",tmp,"example.press.ScanReplay",str(i)])
            (folder/f"fork-{i}.csv.gz").write_bytes(gzip.compress(data,mtime=0))


def verify(folder):
    meta=json.loads((folder/"environment.json").read_text())
    percent=meta.get("percent",1)
    actual=sources()
    if folder.resolve() in (LAB/"replay",LAB/"confirm"):
        with zipfile.ZipFile(LAB/"sources.zip") as z:
            actual={name:hashlib.sha256(z.read(name)).hexdigest() for name in actual}
    if meta["sources"]!=actual or percent not in (1,40):
        raise ValueError("changed overlay or replay")
    groups=defaultdict(list)
    forks=3 if percent==1 else 6
    for fork in range(1,forks+1):
        expected={(n,m,s) for n in RATES for m in MODES for s in range(12)}
        for r in read(folder/f"fork-{fork}.csv.gz"):
            n,m,s=int(r["n"]),r["mode"],int(r["sample"])
            expected.remove((n,m,s))
            scan=m=="SCAN" or (m=="AUTO" and int(r["marked"])>=percent*1000)
            if (r["order"]!=ORDERS[(s+fork)%6] or int(r["fork"])!=fork
                or r["scan"]!=str(scan).lower() or r["finish_scan"]!=str(m=="SCAN").lower()
                or not 0<int(r["marked"])<n or any(int(r[k])<0 for k in
                    ("wake_ns","dispatch_ns","finish_ns","cpu_ns","allocated_B"))):
                raise ValueError((n,m,s,"route or counter"))
            for group in (str(fork),"all"):
                groups[n,m,group].append(r)
        if expected:
            raise ValueError("incomplete replay")
    with (folder/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("rate,mode,fork,marked,scan,stage,n,mean_us,p50_us,p95_us,p99_us,max_us,over50_pct,mean_batch_B".split(","))
        for (n,mode,group),rows in sorted(groups.items()):
            marked,=set(int(r["marked"]) for r in rows)
            scan,=set(r["scan"] for r in rows)
            for k in ("wake","dispatch","inject","finish","cpu"):
                us=sorted((int(r["wake_ns"])+int(r["dispatch_ns"]) if k=="inject"
                          else int(r[k+"_ns"]))/1000 for r in rows)
                metrics=[statistics.fmean(us),*[us[math.ceil(p*len(us))-1] for p in (.5,.95,.99)],
                         max(us),100*sum(t>50000 for t in us)/len(us),
                         statistics.fmean(int(r["allocated_B"]) for r in rows)]
                w.writerow([n,mode,group,marked,scan,k,len(us),*[round(v,4) for v in metrics]])
    print(f"{forks*180} three-way batches verified at {percent}%, route selection and counters OK")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--run",action="store_true")
    parser.add_argument("--percent",type=int,choices=(1,40),default=1)
    args=parser.parse_args()
    if args.run:
        run(args.out,args.percent)
    verify(args.out)
