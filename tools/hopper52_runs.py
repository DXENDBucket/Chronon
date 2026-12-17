"""Measure hopper pulls without instrumenting production mod code. Single host process at a time."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import tempfile
from unittest.mock import patch
import zipfile

import guard49_runs as host
import history50_runs as base
from history50_runs import lab,check,event_order

EXP=lab.ROOT/"experiments/52"
JAVA=[EXP/"Pull52.java",EXP/"Hooks52.java"]
HOOKS={"L":[],"T":["TimePull52"],"C":["CountHoppers52","CountSlots52"]}
ORDER=("LT","TL","TL","LT")
JOBS=["cAC"]+[f"{i}A{m}" for i,pair in enumerate(ORDER) for m in pair]
N=4096


def plan(job):
    feed=[("feed0",N,33,129),("feed26",N,33,129)]
    if job[0] in "13":
        feed.reverse()
    return [("idle",0,128,224),("sparse",64,64,160),*feed]


def transform():
    code=host.JAVA[0].read_text(encoding="utf8")
    for old,new in [
        ('phase.name.equals("feed")','phase.name.startsWith("feed")'),
        ('in[i].setItem(0,','in[i].setItem(phase.name.equals("feed26")?26:0,'),
        ('queue=server.getPendingTasksCount();','Pull52.reset();\n        queue=server.getPendingTasksCount();'),
        ('last=done;','Pull52.finishTick();\n        last=done;'),
        ('Files.writeString(Path.of("ticks.csv"),log);','Pull52.finish();\n                Files.writeString(Path.of("ticks.csv"),log);')
    ]:
        check(code.count(old)==1,"instrumentation drift")
        code=code.replace(old,new)
    return code


def sources():
    return base.sources() | {f.relative_to(lab.ROOT).as_posix():lab.digest(f) for f in [*JAVA,Path(__file__)]}


def mixins(probe,path,extras):
    with zipfile.ZipFile(probe) as src,zipfile.ZipFile(path,"w") as dst:
        for name in src.namelist():
            data=src.read(name)
            if name=="guard49.mixins.json":
                conf=json.loads(data)
                conf["mixins"].extend(extras)
                data=json.dumps(conf).encode()
            dst.writestr(zipfile.ZipInfo(name),data)
    return path


def build(tmp,reference,code,java,hooks):
    root=tmp/"instrument"
    root.mkdir()
    bench=root/"Bench49.java"
    bench.write_text(code,encoding="utf8",newline="\n")
    with patch.object(host,"JAVA",[bench,host.JAVA[1],*java]):
        raw=host.probes(root,reference)["time"]
    return {mode:mixins(raw,root/(mode+".jar"),extras) for mode,extras in hooks.items()}


def annotated(rows,stages):
    check(len(rows)==sum(s[3] for s in stages),"tick coverage")
    i=0
    for phase,n,warm,length in stages:
        pulse=phase.startswith("feed")
        pending=0 if pulse else n*(length//8)
        for step in range(length):
            r=rows[i]
            age=60+i
            check((r["tick"],r["phase"],r["t"])==(age,phase,step-warm),"plan")
            check(r["levels"]==(3 if age<301 else 1),"dimensions")
            made,added,_=host.expected(n,"feed" if pulse else phase,step,length,"A")
            check(r["made"]==made==r["attempts"] and r["added"]==added and
                  r["order"]==event_order(made) and r["signals"]==r["calls"]==0,"delivery")
            pending+=added-made
            check(pending>=0 and (step+1<length or pending==0),"undrained")
            check(r["wall_ns"]>=r["blocks_ns"]>0 and r["cpu1"]>=r["cpu0"]>=0 and
                  min(r[k] for k in ("begin_ns","alloc_B","heap_B","qin","qout","done","saves"))>=0,"timing")
            if i:
                check(r["begin_ns"]>=rows[i-1]["begin_ns"]+rows[i-1]["wall_ns"],"overlap")
            yield dict(r,step=step,pending=pending)
            i+=1


def predicted(phase,step,n,length):
    if not phase.startswith("feed"):
        return N,27*N,0
    # The press precedes the hopper. At +8 the hopper pushes and probes the now empty source.
    # At +16 the press finishes before a possible new pull. The last step drains without a refill.
    pulls=N if step%8==0 else N-n
    moved=n if step%16==0 and step+1<length else 0
    slots=27*pulls-(26 if phase=="feed0" else 0)*moved
    return pulls,slots,moved


def diagnostics(rows,details,mode,stages):
    lookup={s[0]:s for s in stages}
    for r,d in zip(rows,details,strict=True):
        phase,n,_,length=lookup[r["phase"]]
        pulls,slots,moved=predicted(phase,r["step"],n,length)
        check(r["tick"]==d["tick"],"diagnostic alignment")
        check(d["order_error"]==d["other"]==d["vanilla"]==0,"unexpected handler, order or fallback")
        counts=tuple(d[k] for k in ("tickers","pulls","simulated","hits","commit","moved"))
        check(counts==((N,pulls,slots,moved,moved,moved) if mode=="C" else (0,)*6),"counter model")
        check(d["clocked"]==(pulls if mode=="T" else 0),"timing coverage")
        check(min(d["span_ns"],d["adjacent_ns"])>=0 and
              d["span_ns"]+d["adjacent_ns"]<=r["blocks_ns"],"span bounds")
        if not d["clocked"]:
            check(d["span_ns"]==d["adjacent_ns"]==0,"unexpected timing")
        yield dict(r,**d)


def validate(rows,job):
    list(annotated(rows,plan(job)))


def setup(jobs,stages,files,code):
    meta=base.config(jobs)
    meta["plans"]={k:stages(k) for k in jobs}
    meta["sources"]=files
    meta["generated"]=hashlib.sha256(code.encode()).hexdigest()
    return meta


def run(out):
    code=transform()
    meta=setup(JOBS,plan,sources(),code)
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,jars=base.setup(tmp)
        probes=build(tmp,jars["A"],code,JAVA,HOOKS)
        meta["jars"]={k:lab.digest(v) for k,v in {"A":jars["A"],**probes}.items()}
        for job in JOBS:
            mode=job[-1]
            print("Starting",job,flush=True)
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                work=Path(folder)
                with patch.object(host,"plan",plan),patch.object(host,"validate",validate):
                    host.execute(work,source,{"A":jars["A"],"time":probes[mode]},job,out)
                detail=out/(job+"-pull.csv.gz")
                detail.write_bytes(gzip.compress((work/"pull.csv").read_bytes(),mtime=0))
                rows=annotated(host.records(out/(job+".csv.gz")),plan(job))
                list(diagnostics(rows,host.records(detail),mode,plan(job)))
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
