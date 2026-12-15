"""Validate the fixed-order density sweep and compare peaks, idle ticks and cycles."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
import statistics
import sys

from lab import ROOT, digest
from library_report import read, verify_sources
from press_report import ORDERS, NEVER

RATES = (100,250,500,750,1000,1250,1500,2000,3000,4000,6000,10000,25000,50000,100000)
MODES = ("poll","bucket","bitmap")
LABELS = ("inject","finish","idle","cycle")


def check_run(folder, pair, groups, modes=MODES):
    rows = read(folder/f"pair-{pair}.csv.gz")
    if len(rows) != len(RATES)*256+1:
        raise ValueError(f"incomplete fork {pair}")
    total = 0
    sequence = RATES if pair%2 else RATES[::-1]
    for index, r in enumerate(rows):
        setup = index==0
        t = max(0,index-1)
        block, offset = divmod(t,256)
        cycle, phase = divmod(offset,32)
        n = 0 if setup else sequence[block]
        inputs = n if phase==0 else 0
        due = n if phase==8 else 0
        total += due
        pending = n if phase<8 else 0
        next_tick = t+8-phase if pending else NEVER
        order = ORDERS[4][(cycle+phase+pair-1)%6]
        stage = "setup" if setup else "warm" if cycle<2 else "run"
        fields = ("rate","offset","inserted","total","pending","next",*(m+"_calls" for m in modes))
        calls = 100000 if setup else inputs+due
        expected = (n,offset,inputs,total,pending,next_tick,0 if setup else 100000,calls,calls)
        if (tuple(int(r[k]) for k in fields)!=expected or r["stage"]!=stage
                or r["order"]!=order or r["shuffle"]!="true"):
            raise ValueError((pair,index,r,expected))
        for mode in modes:
            if min(int(r[mode+k]) for k in ("_ns","_cpu_ns","_B"))<0:
                raise ValueError((pair,t,mode,"invalid counter"))
            if "batch" in modes and mode!="poll":
                elapsed=int(r[mode+"_input_ns"])
                if not 0<=elapsed<=int(r[mode+"_ns"]) or (not inputs and elapsed):
                    raise ValueError((pair,t,mode,"invalid input time"))
        if int(r["used_B"])<=0:
            raise ValueError("missing memory sample")
        if stage=="warm":
            continue
        label = "inject" if inputs else "finish" if due else "idle"
        for kind in (("setup",) if setup else (label,"cycle")):
            for group in ("all",str(pair)):
                groups[n,kind,group].append(r)
    for n in RATES:
        for kind in ("inject","finish"):
            if sorted(r["order"] for r in groups[n,kind,str(pair)])!=sorted(ORDERS[4]):
                raise ValueError((pair,n,kind,"unbalanced order"))
    print(f"JVM {pair}: {len(rows)} rows, {total} finished, zero pending, six balanced orders")


def mean_us(rows,mode):
    return statistics.fmean(int(r[mode+"_ns"]) for r in rows)/1000


def report(folder, modes=MODES):
    meta = json.loads((folder/"environment.json").read_text())
    verify_sources(folder,meta)
    alpha=4 if folder.resolve()==ROOT/"experiments/08/results" else 5
    if (digest(ROOT/f"dist/chronon-neoforge-1.21.1-0.1.0-alpha.{alpha}.jar")!=meta["library"]
            or digest(ROOT/"experiments/01/results/snapshot.zip")!=meta["world"]
            or ("-Dchronon.batchInputs=true" in meta["jvm"])!=("batch" in modes)
            or "-Dchronon.density=true" not in meta["jvm"]):
        raise ValueError("wrong library, snapshot or launch mode")
    groups=defaultdict(list)
    for pair in range(1,7):
        check_run(folder,pair,groups,modes)
    with (folder/"summary.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("rate,phase,pair,mode,n,mean_us,p50_us,p95_us,p99_us,max_us,over50_pct,mean_cpu_us,cpu_nonzero,mean_B,heap_max_B,over100us,over1ms,over10ms".split(","))
        for (rate,phase,pair),rows in sorted(groups.items()):
            for mode in modes:
                us=sorted(int(r[mode+"_ns"])/1000 for r in rows)
                cpu=[int(r[mode+"_cpu_ns"])/1000 for r in rows]
                metrics=[statistics.fmean(us),*[us[math.ceil(p*len(us))-1] for p in (.5,.95,.99)],
                         max(us),100*sum(t>50000 for t in us)/len(us),statistics.fmean(cpu),
                         sum(t>0 for t in cpu),statistics.fmean(int(r[mode+"_B"]) for r in rows),
                         max(int(r["used_B"]) for r in rows),*[sum(t>x for t in us) for x in (100,1000,10000)]]
                w.writerow([rate,phase,pair,mode,len(rows),*[round(v,4) for v in metrics]])
    with (folder/"comparisons.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("rate,phase,mode,poll_mean_us,mode_mean_us,poll_wins,ratio_min,ratio_max,ratio_up,ratio_down".split(","))
        for n in RATES:
            for label in LABELS:
                all_rows=groups[n,label,"all"]
                for mode in modes[1:]:
                    ratios=[]
                    for i in range(1,7):
                        rows=groups[n,label,str(i)]
                        ratios.append(mean_us(rows,mode)/mean_us(rows,"poll"))
                    values=[mean_us(all_rows,"poll"),mean_us(all_rows,mode),sum(v>1 for v in ratios),
                            min(ratios),max(ratios),statistics.fmean(ratios[::2]),statistics.fmean(ratios[1::2])]
                    w.writerow([n,label,mode,*[round(v,4) for v in values]])
    return groups


if __name__=="__main__":
    report(Path(sys.argv[1]))
