"""Reopen the first #319 pair, match both disks and locate ordinary walk clicks in the server loop."""
from collections import defaultdict
from pathlib import Path
from unittest.mock import patch
import argparse
import walk320_runs as d
import walk293_report as old
from admission318_report import chain,check,items,v,write

def inputs(key,events):
    parts=defaultdict(list)
    ticks=items(events,"tick")
    waits=items(events,"wait")
    ends=items(events,"waitEnd")
    check(ticks and waits and ends and all(x["ns"]<=y["ns"] for x,y in zip(events,events[1:])),"timeline")
    for e in events:
        if e["event"] in ("posted","runPacket"):
            check(e["a"]>0,"packet not bound")
            parts[e["a"]].append(e)
        if e["event"] in ("qOffer","qAdded","qHead","qGate","qTake","qRun"):
            check(e["c"]==7,"incomplete taps")
            parts[e["x"]].append(e)
    tasks=[chain(group) for group in parts.values()]
    check([t["id"] for t in tasks]==list(range(1,len(tasks)+1)),"packet list")
    use,=[t for t in tasks if t["kind"]==2]
    check(len(waits) in (len(ends),len(ends)+1) and all(x["ns"]<=y["ns"] and
          x["step"]==y["step"] for x,y in zip(waits,ends)),"wait phases")
    def phase(value):
        last=[e for e in events if e["event"] in ("tick","tickEnd","wait","waitEnd") and e["ns"]<=value][-1]
        return last["event"],last["step"]
    def describe(t):
        stage,step=phase(t["main"])
        return dict(job=key,**t,handler_phase=stage,handler_step=step,add_phase=phase(t["added"])[0],
            queue=t["head"]-t["added"],delivery=t["main"]-t["posted"])
    clicks=describe(use)
    last=max(t["main"] for t in tasks if t["kind"]==1)
    moves=sum(t["kind"]==3 and last<t["main"]<=use["posted"] for t in tasks)
    check(moves>0,"no movement after final position acknowledgment")
    clock=clicks["handler_step"]
    def edge(name):
        e,=[e for e in items(events,name) if e["step"]==clock]
        return e["ns"]-use["posted"]
    clicks.update(movements=moves,**{n:edge(n) for n in ("tick","tickEnd","wait","waitEnd")})
    check(clicks["tick"]<=clicks["tickEnd"]<=clicks["wait"]<=clicks["waitEnd"],"overlap")
    return [describe(t) for t in tasks],clicks

def report(root,out,ref):
    out.mkdir(parents=True,exist_ok=True)
    stamp=d.sources()
    with patch.object(old.d,"JOBS",d.JOBS),patch.object(old.d,"sources",return_value=stamp):
        old.verify(root,out,ref,slots=d.prev.SLOTS,supply=28)
    path=root/"runs"
    hashes={(path/f"{key}-observe.txt").read_text() for key in d.JOBS}
    check(len(hashes)==1 and len(next(iter(hashes)))==64,"different observers")
    t=defaultdict(list)
    for key in d.JOBS:
        tasks,click=inputs(key,v.parse(path/f"{key}-queue.csv.gz"))
        t["tasks"].extend(tasks)
        t["click"].append(click)
    write(t,out)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--ref",type=Path,default=d.EXP.parent/"319")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    report(a.root,a.output,a.ref)
