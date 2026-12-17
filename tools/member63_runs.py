"""Small standalone Java experiments, with fresh JVMs and raw samples outside the timed loops."""
import argparse
import csv
import gzip
import io
import json
import math
from pathlib import Path
from statistics import mean
import subprocess
import tempfile

import lab
from line48_runs import check

EXP=lab.ROOT/"experiments/63"
JAVA=EXP/"Member63.java"
JOBS=list(range(4))
FLAGS=["-Xms1G","-Xmx3G","-XX:+UseG1GC","-Dfile.encoding=UTF-8"]


def sources(files):
    files=set(files)|{Path(__file__),lab.ROOT/"tools/lab.py",lab.ROOT/"tools/line48_runs.py"}
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in sorted(files)}


def info(cmd):
    return subprocess.check_output(cmd,stderr=subprocess.STDOUT,encoding="utf8",errors="replace").splitlines()


def environment(files,jobs,flags):
    hardware=info(["powershell.exe","-NoProfile","-Command",
        "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
        "[Environment]::OSVersion.Version.ToString()"])
    return dict(base=info(["git","rev-parse","HEAD"])[0],sources=sources(files),jobs=jobs,hardware=hardware,
                java=info([lab.BIN/"java","-version"]),javac=info([lab.BIN/"javac","-version"]),flags=flags)


def collect(out,java,files,jobs=JOBS,flags=FLAGS,extra=()):
    meta=environment([java,*files,*extra],jobs,flags)
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","-encoding","UTF-8","--release","21","-d",tmp,java,*extra],
                       check=True)
        meta["classes"]=lab.manifest(Path(tmp))
        for j in jobs:
            raw=subprocess.check_output([lab.BIN/"java",*flags,"-cp",tmp,java.stem,str(j)],cwd=tmp,timeout=180)
            check(raw and len(raw)<64*1024*1024,"raw output")
            (out/f"{j}.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
    check(meta["sources"]==sources([java,*files,*extra]),"source changed")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


def inputs(root,java,files,jobs=JOBS,flags=FLAGS,extra=()):
    folder=root/"runs"
    meta=json.loads((folder/"manifest.json").read_text())
    check(meta["sources"]==sources([java,*files,*extra]) and meta["jobs"]==jobs and
          meta["flags"]==flags and meta["javac"][0].startswith("javac 21") and
          java.stem+".class" in meta["classes"] and len(meta["hardware"])==3,"provenance")
    check(set(meta["files"])=={f"{j}.csv.gz" for j in jobs},"job count")
    for j in jobs:
        f=folder/f"{j}.csv.gz"
        check(meta["files"][f.name]==lab.digest(f),"raw digest")
        yield j,list(csv.DictReader(io.StringIO(gzip.decompress(f.read_bytes()).decode("utf8"))))


def stats(rows):
    wall=sorted(t["wall_ns"] for t in rows)
    n=len(wall)
    def q(p):
        return round(wall[math.ceil(n*p)-1]/1000,3)
    over=sum(t>50_000_000 for t in wall)
    return dict(ticks=n,mean_us=round(mean(wall)/1000,3),p50_us=q(.5),p95_us=q(.95),p99_us=q(.99),max_us=q(1),
                over50=over,over50_pct=round(100*over/n,4),
                cpu_us=round(mean(t["cpu_ns"] for t in rows)/1000,3),
                alloc_B=round(mean(t["alloc_B"] for t in rows),2),
                heap_peak_MiB=round(max(t["heap_B"] for t in rows)/2**20,2))


def write(out,**tables):
    out.mkdir(exist_ok=True,parents=True)
    for name,table in tables.items():
        rows=list(table)
        with (out/(name+".csv")).open("w",encoding="utf8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


def runner(fn):
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    fn(p.parse_args().folder)


def reporter(fn):
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    fn(args.root,args.output)


if __name__=="__main__":
    runner(lambda out: collect(out,JAVA,[]))
