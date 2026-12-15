"""Verify experiments 05 through 07 against an independent eight-tick queue."""
import csv
from collections import defaultdict, deque
import json
import math
from pathlib import Path
import statistics
import sys

from lab import ROOT, digest
from library_report import read, verify_sources

RATES = (0, 10, 100, 500, 1000, 5000, 100000)
NEVER = 2**63-1
MODES = {2:("poll","event"),3:("poll","heap","bucket"),4:("poll","bucket","bitmap")}
ORDERS = {3:("phb","pbh","hpb","hbp","bph","bhp"),4:("pbm","pmb","bpm","bmp","mpb","mbp")}
# The original --press workload is unchanged when --batch is off.
MODES[5], ORDERS[5] = MODES[4], ORDERS[4]


def plan(triple=False):
    yield "setup", 0, 0, 0, 0, 0, NEVER, 100000
    due = deque([0]*8)
    tick = total = 0
    for rate in RATES + ((100000,) if triple else ()):
        for offset in range(200):
            stage = "warm" if offset < 64 else "run" if offset < 192 else "drain"
            new = 0 if stage == "drain" or (rate == 100000 and offset % 32) else rate
            completed = due.popleft()
            due.append(new)
            total += completed
            earliest = next((tick+i for i,n in enumerate(due,1) if n), NEVER)
            yield stage, rate, offset, new, total, sum(due), earliest, new+completed
            tick += 1


def check_run(folder, pair, version, groups):
    triple = version in ORDERS
    rows = read(folder/f"pair-{pair}.csv.gz")
    for index, (row, expected) in enumerate(zip(rows, plan(triple), strict=True)):
        tick = max(index-1,0)
        shuffle = tick >= 1400
        stage, rate, offset, n, total, pending, _, calls = expected
        actual = (row["stage"], *(int(row[k]) for k in
                  ("rate","offset","inserted","total","pending","next")))
        if actual != expected[:-1]:
            raise ValueError((pair, actual, expected))
        if triple:
            if row["order"] != ORDERS[version][(tick+pair-1)%6] or row["shuffle"] != str(shuffle).lower():
                raise ValueError((pair,tick,"order"))
        elif row["poll_first"] != str((offset+pair)%2==0).lower():
            raise ValueError((pair,tick,"poll order"))
        for mode in MODES[version]:
            count = (0 if stage == "setup" else 100000) if mode=="poll" else calls
            if int(row[mode+"_calls"]) != count:
                raise ValueError((pair,tick,mode,"calls"))
            if any(int(row[mode+k])<0 for k in ("_ns","_cpu_ns","_B")):
                raise ValueError("counter unavailable")
        if stage in ("setup","run"):
            phases = ["setup" if stage=="setup" else str(rate)]
            if rate==100000 and calls:
                phases.append("inject" if n else "finish")
            for phase in phases:
                for group in (pair,"all"):
                    groups[("shuffled_" if shuffle else "")+phase,group].append(row)
    if pending:
        raise ValueError("unfinished work")
    print(f"Pair {pair}: {total} items finished, zero pending, {len(rows)} rows verified")


def report(folder):
    meta = json.loads((folder/"environment.json").read_text())
    verify_sources(folder,meta)
    for version in MODES:
        jar = ROOT/f"dist/chronon-neoforge-1.21.1-0.1.0-alpha.{version}.jar"
        if jar.is_file() and digest(jar)==meta["library"]:
            break
    else:
        raise ValueError("library mismatch")
    triple = version in ORDERS
    if digest(ROOT/"experiments/01/results/snapshot.zip") != meta["world"]:
        raise ValueError("snapshot mismatch")

    groups = defaultdict(list)
    for pair in range(1,7 if triple else 4):
        check_run(folder,pair,version,groups)

    with (folder/"summary.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow("phase,pair,mode,n,mean_us,p50_us,p95_us,p99_us,max_us,over50_pct,mean_cpu_us,cpu_nonzero,mean_B,mean_calls,heap_max_B,over100us,over1ms,over10ms".split(","))
        for (phase, pair), rows in groups.items():
            for mode in MODES[version]:
                us = sorted(int(r[mode+"_ns"])/1000 for r in rows)
                cpu = [int(r[mode+"_cpu_ns"])/1000 for r in rows]
                metrics = [statistics.fmean(us), *[us[math.ceil(p*len(us))-1] for p in (.5,.95,.99)],
                           max(us), 100*sum(t>50000 for t in us)/len(us), statistics.fmean(cpu),
                           sum(t>0 for t in cpu), statistics.fmean(int(r[mode+"_B"]) for r in rows),
                           statistics.fmean(int(r[mode+"_calls"]) for r in rows),
                           max(int(r["used_B" if triple else "heap_B"]) for r in rows),
                           *[sum(t>budget for t in us) for budget in (100,1000,10000)]]
                w.writerow([phase,pair,mode,len(us),*[round(v,4) for v in metrics]])


if __name__=="__main__":
    report(Path(sys.argv[1]))
