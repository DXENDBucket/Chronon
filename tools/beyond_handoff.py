"""Replay the original edge decomposition, audited experiments, closed-probe controls and gameplay."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from beyond_objects import ROOT,verify
from beyond_readiness import load


def compare(folder):
    src=ROOT/"experiments"
    target=folder/"250"
    subprocess.run([sys.executable,"-S","-X","utf8",ROOT/"tools/edge250_report.py",
                    src/"249","--output",target],check=True,cwd=ROOT)
    files=lambda p:{q.name:q.read_bytes() for q in p.glob("*.csv")}
    expected=files(src/"250")
    if not expected or files(target)!=expected:raise ValueError("round 250")
    print("250",len(expected),"outputs matched",flush=True)


def summary():
    count=0
    for n in (251,252,253):
        rows=[r for r in load(n,"timing") if r["scope"]=="loop" and r["scene"]==r["part"]=="all"]
        stock=load(n,"stock")[1:]
        jobs={r["job"] for r in rows}
        if (len(jobs)!={251:2,252:1,253:7}[n] or len(jobs)!=len(rows)
                or len(stock)!=len(rows) or {s["job"] for s in stock}!=jobs
                or any((int(s["physical"]),int(s["native"]))!=(40960,0) for s in stock)
                or any((int(r["n"]),int(r["sent"]),int(r["checks"]))!=(768,40960,98304) for r in rows)):
            raise ValueError(f"trial scope {n}")
        count+=len(jobs)
        print(n,len(rows),"trials",sum(int(r["over50"]) for r in rows),"over 50 ms")
    raw=(ROOT/"experiments/252/rejected.txt").read_text(encoding="ascii")
    if not all("unsafe handoff "+str(t) in raw for t in (238,146)):
        raise ValueError("lost rejection")
    rejection=(ROOT/"experiments/253/rejected.txt").read_text(encoding="ascii")
    if "LATE ns=42702300 budget=40681700" not in rejection:
        raise ValueError("missing timed overrun")
    print(count*768,"full intervals, 3 rejected timer attempts excluded")
    for v in load(253,"contrast"):
        if v["scene"]=="all":
            print(v["order"],v["contrast"],v["pct"],"%, p99 delta",v["p99_us"],"us")
    boots=load(254,"boots")
    if len(boots)!=12:raise ValueError("missing boots")
    print(len(boots),"gameplay and recovery server sessions")
    total=sum(len(list((ROOT/"experiments"/str(n)).glob("*.csv"))) for n in range(250,255))
    print(total,"CSV files matched across rounds 250-254")


if __name__=="__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    cache=ROOT/".local"
    cache.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        compare(Path(tmp))
        verify(Path(tmp),("borrow251","wake252","notify253","play254"),251,{})
    summary()
