"""Correlate real QPC issue windows with exact in-server decisions. Two isolated clients."""
import csv
import gzip
from pathlib import Path
import re
import time
from unittest.mock import patch

import cover219_runs as base
from cover219_runs import lab,modified,check

EXP=lab.ROOT/"experiments/226"
JAVA=EXP/"Witness.java"
A,B=(208.5,99.5),(223.5,111.5)
PATHS={
    "0T":(8,5,[A,B,A,B,A,B]),
    "1T":(6,6,[(x+0.5,3.5) for x in (10,*base.MOVES)]),
    "2T":(8,5,[(x,8.0) for x in (-120.,-119.9999,-120.0001,-120.5,-121.5,-120.)]),
}
JOBS=list(PATHS)


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (JAVA,Path(__file__))}


def instrument(paths,root):
    return [*modified(base.instrument(paths,root),root,{
        "Agent.java":[("Cover.premain(jvm);","Cover.premain(jvm);\n        Witness.premain(jvm);")],
        "Loop.java":[("Cover.step(index);","Witness.step(index,now);\n        Cover.step(index);")],
        "Cover.java":[("if(Thread.currentThread()==main && active) values[id]++;",
                       "if(Thread.currentThread()==main && active) { values[id]++; Witness.count(id); }"),
                      ("        // Fingerprints only.","        Witness.position(key);\n        // Fingerprints only.")]}),
        JAVA]


def command(i,j):
    x,z=PATHS[j][2][i]
    actions=[f"tp ChrononTwo {x} -60 {z} 0 39"]
    if j=="2T" and i in (3,5):
        actions.append("gamemode "+("spectator" if i==3 else "survival")+" ChrononTwo")
    return actions


def run(home,out,j,port,args,extra=()):
    v,s,points=PATHS[j]
    issued=[]
    class Driver(base.b.Server):
        armed=False

        def sync(self,*commands):
            if self.armed and commands[0].startswith("tp ChrononTwo "):
                i=len(issued)+1
                check(commands==(f"tp ChrononTwo {base.MOVES[i-1]}.5 -60 3.5 0 39",),"move")
                actions=command(i,j)
                t=time.perf_counter_ns()
                answer=super().sync(*actions)
                issued.append((128*i,t,time.perf_counter_ns()))
                return answer
            return super().sync(*commands)

    def attach(stack,server,args,arm,a):
        people=base.ATTACH(stack,server,args,"M")
        if j!="1T":
            server.sync(*command(0,j))
            time.sleep(6)
        server.armed=True
        return people

    with patch.object(base,"distances",lambda _: (v,s)),patch.object(base.b,"Server",Driver),patch.object(base,"attach",attach):
        info=base.sample(home,out,j,port,args,extra=extra)
    with (out/(j+"-issued.csv")).open("w",encoding="ascii",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(("gate","command","barrier"))
        w.writerows(issued)
    profile=sorted(line for line in (home/"server.properties").read_text(encoding="ascii").splitlines()
                   if line.startswith(("simulation-distance=","view-distance=")))
    (out/(j+"-profile.txt")).write_text("\n".join(profile)+"\n",encoding="ascii",newline="\n")
    return info


def sample(home,out,j,port,args):
    info=run(home,out,j,port,args)
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    evidence=re.findall(r"(?:WITNESS |Set ChrononTwo's game mode to )[^\r\n]*",log)
    (out/(j+"-witness.txt")).write_text("\n".join(evidence)+"\n",encoding="ascii",newline="\n")
    for name in ("points226.bin","events226.csv"):
        raw=(home/name).read_bytes()
        (out/(j+"-"+name+".gz")).write_bytes(gzip.compress(raw,mtime=0))
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
