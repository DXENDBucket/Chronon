"""Meter a fueled Demo 6 factory, without simulated inventories or a load generator inside the tick."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import loader_direct as direct
from loader_direct import lab,check,base
from bound192_runs import modified
import bound192_runs
import industrial188_runs as prior
from industrial188_runs import invoke,qa

EXP=lab.ROOT/"experiments/198"
PROBE=EXP/"Probe.java"
JOBS=[str(i)+a for i,order in enumerate(("PS","SP","PS")) for a in order]
OPEN="fill 2 2 1 9 30 13 minecraft:air replace minecraft:redstone_block"


def sources():
    return direct.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (PROBE,Path(__file__),Path(bound192_runs.__file__),Path(qa.__file__),Path(prior.__file__))}


def install(home):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root=Path(tmp)
        paths=modified(direct.compile_sources(root),root,{
            "Agent.java":[("        start=System.nanoTime();","        Probe.begin();\n        start=System.nanoTime();"),
                ("        engine.tick();\n        append(System.nanoTime()-start);","""        long mid=System.nanoTime();
        engine.tick();
        long end=System.nanoTime();
        append(end-start);
        Probe.end(engine,start,mid,end);""")],
            "Ledger.java":[("    int records()", "    long quantity(int i) { return totals[i]; }\n    int records()")],
            "Adapter.java":[("    int players()", """    private final Method tasks=lookup("getPendingTasksCount");
    int queue() { return (int)call(tasks,server); }
    int players()""")],
            "Engine.java":[("    void tick() {","""    long checks,fold;
    Ledger inventory() { return b; }
    long time() { return last; }
    int queue() { return game.queue(); }
    void tick() {
        checks=fold=0;"""),("            if(trace) System.out.println(","""            checks++;
            fold=fold*1000003L+31L*(31L*(31L*i+id)+out)+in+1009L*before+1013L*b.held(id);
            if(trace) System.out.println(""")]})
        with patch.object(base,"JAVA",[*paths,PROBE]):
            return base.install(home)


def dock(i):
    return (2+7*(i%2),1+4*(i//8),1+4*((i//2)%4))


def fixture():
    yield "forceload add -16 -16 31 31"
    for i in range(4):
        yield f"chronon unbind {i}"
    for i in range(64):
        x,y,z=dock(i)
        raw="coal" if i>=32 else ("cobbled_deepslate" if i%2 else "cobblestone")
        yield f"setblock {x} {y+1} {z} minecraft:redstone_block"
        yield f"setblock {x} {y} {z} minecraft:gold_block"
        yield f"setblock {x-1} {y} {z} minecraft:barrel"
        yield f"setblock {x+1} {y} {z} minecraft:barrel"
        yield f"setblock {x+2} {y-1} {z} minecraft:stone"
        yield f"setblock {x+2} {y} {z} minecraft:comparator[facing=west]"
        if i<32 and i%4<2:
            yield f"setblock {x+1} {y-2} {z} minecraft:barrel"
            yield f"setblock {x+1} {y-1} {z} minecraft:hopper[facing=down]"
        for slot,n in enumerate((64,16)):
            yield f"item replace block {x-1} {y} {z} container.{slot} with minecraft:{raw} {n}"
        yield f"chronon bind {i} {x} {y} {z}"
        yield f"chronon route {i} {99999999-i%32}"


class Server(qa.Server):
    def __exit__(self,*exc):
        super().__exit__(True,None,None)
        if exc[0] is None:
            log=self.read()
            check(self.proc.returncode==0 and "All dimensions are saved" in log and
                  not any(s in log for s in ("Failed to save","Failed to store","Exception in thread",
                  "Encountered an unexpected","Unknown or incomplete","<--[HERE]","joined the game","LIVE reply rejected")),
                  "trial "+log[-700:])


def sample(home,out,j,port):
    with Server(home,port,"trial","-Xlog:gc:file=trial-gc.log:uptimenanos,tags") as s:
        s.sync(*(["tick sprint 920t"] if j[-1]=="S" else []),OPEN)
        s.wait("LIVE measured 768",timeout=110)
        if j[-1]=="S":
            s.wait("Sprint completed")
        s.sync("chronon","save-all flush")
    lines=re.findall(r"(?:LIVE (?:module=|tickHook=|ready |measured |reply )|Sprint completed|All dimensions are saved)[^\r\n]*",s.read())
    (out/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"factory.csv").read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    base.legacy.shared.snapshot(home/"world",out,j)


def run(out,port):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        seed=Path(tmp)/"seed"
        server=install(seed)
        subprocess.run(invoke(seed,"--prepare"),check=True)
        with prior.Live(seed,port,"fixture") as s:
            s.sync(*fixture(),"chronon","save-all flush")
            check("ports=64 in=0,0,0 out=0,0" in s.read() and s.read().count("LIVE reply bound=")==64,"build "+s.read()[-700:])
        snapshot=lab.manifest(seed/"world")
        for j in JOBS:
            print("Starting",j,flush=True)
            with tempfile.TemporaryDirectory(dir=tmp) as sub:
                home=Path(sub)/"factory"
                shutil.copytree(seed,home)
                check(lab.manifest(home/"world")==snapshot,"snapshot")
                sample(home,out,j,port)
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              os=platform.platform(),sources=sources(),server=server,flags=lab.FLAGS,jobs=JOBS,
              snapshot=snapshot,files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25582)
    args=p.parse_args()
    run(args.output,args.port)
