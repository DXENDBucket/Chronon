"""Exact outcomes and per-fork timing, retaining density, order and initial phase."""
import csv
import gzip
import re
from statistics import mean

import columns134_runs as d
from columns134_runs import lab,check
from cuts123_report import dist
from cross61_report import cli,write,old

CASES=[s+str(n) for s in ("sync","mixed") for n in (0,1,8,64)]


def witness(text):
    check(text=="""P prev=1 next=6 cancel=2 made=1 expired=1
C prev=1 next=6 cancel=2 made=1 expired=1
X prev=1 next=7 cancel=0 made=3 expired=1
""","negative control")


def run(path,i):
    with gzip.open(path/f"{i}.csv.gz","rt") as src:
        rows=list(csv.DictReader(src))
    check(len(rows)==16*1024,"length")
    for j in range(8):
        idx=(j+i*3)%8
        scene=CASES[idx]
        order="CP" if (i+idx)%2 else "PC"
        density=int(re.search(r"\d+",scene)[0])
        sig=None
        for k,arm in enumerate(order):
            start=1024*(j*2+k)
            part=rows[start:start+1024]
            check(all((r["scene"],r["arm"],int(r["tick"]))==(scene,arm,t) and int(r["ns"])>0
                      for t,r in enumerate(part)),"sequence")
            fields=("cpu","bytes","heap","digest","total","events")
            check(len({tuple(r[key] for key in fields) for r in part})==1,"totals")
            cpu,allocated,heap,digest,total,events=[int(part[0][key]) for key in fields]
            check(total==61440*192 and events==total*density//64 and (sig is None or digest==sig),
                  "ledger and trace")
            sig=digest
            yield dict(run=i,scene=scene,density=density,order=order,arm=arm,**dist([int(r["ns"]) for r in part]),
                       cpu_us=cpu/1024000,alloc_B=allocated/1024,heap_B=heap,output=128*61440,events=events*2//3)


def report(root,out):
    path=root/"runs"
    meta=old.manifest(path,["counter.txt"]+[f"{i}.{e}" for i in d.JOBS for e in ("csv.gz","txt")])
    check(meta["sources"]==d.sources() and meta["runs"]==len(d.JOBS) and meta["flags"]==d.FLAGS,"sources")
    witness((path/"counter.txt").read_text())
    traces={(path/f"{i}.txt").read_text() for i in d.JOBS}
    check(len(traces)==1 and re.fullmatch(r"lanes=524288 events=[1-9]\d* canceled=[1-9]\d* made=[1-9]\d*\n"
          r"visible=B1/1/6;\n",next(iter(traces))),"random differential")
    stages=[r for i in d.JOBS for r in run(path,i)]
    summary=[]
    for name in CASES:
        by={(r["run"],r["arm"]):r for r in stages if r["scene"]==name}
        check(sum(by[i,"C"]["order"]=="PC" for i in d.JOBS)==2,"rotation")
        delta=[by[i,"P"]["mean_us"]-by[i,"C"]["mean_us"] for i in d.JOBS]
        summary.append(dict(scene=name,events=by[0,"C"]["events"],wins=sum(v>0 for v in delta),
                   tail_wins=sum(by[i,"P"]["p99_us"]>by[i,"C"]["p99_us"] for i in d.JOBS),
                   min_delta=min(delta),max_delta=max(delta),**{a+"_"+k:mean(by[i,a][k] for i in d.JOBS)
                   for a in "PC" for k in ("mean_us","p50_us","p95_us","p99_us","cpu_us","alloc_B")}))
    write(dict(stages=stages,summary=summary),out)


if __name__=="__main__":
    cli(report)
