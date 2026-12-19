"""Pay for 40,960 real products, shut down, then drain by filter into real barrels on a cold JVM."""
import argparse
import gzip
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch
import grid206_runs as g
import depot209_runs as q
from grid206_runs import check,phase,lab,modified,qa,nbt

EXP=lab.ROOT/"experiments/212"
JOBS=[str(i)+arm for i,order in enumerate(("SG","GS","SG")) for arm in order]
OPEN="fill 1 2 1 13 159 29 minecraft:air replace minecraft:redstone_block"


def sources():
    return q.build.sources()|g.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                           for p in (Path(__file__),Path(q.__file__))}


def instrument(paths,root):
    files=g.instrument(paths,root)
    return modified(files,root,{
        "Engine.java":[("    private final Depot depot;", "    final Depot depot;"),
            ("            plan.observer().after(i,time,id,before+stock,", """            int auditAfter=b.held(id)+(shipping?depot.count(rule):0);
            plan.observer().after(i,time,id,before+stock,"""),
            ("                    b.held(id)+(shipping?depot.count(rule):0));","                    auditAfter);"),
            ("1009L*before+1013L*b.held(id);","1009L*(before+stock)+1013L*auditAfter;")],
        "Depot.java":[("        v[0]=MAGIC;", "        Probe.payload+=4L*v.length;\n        v[0]=MAGIC;")],
        "Probe.java":[("    static long cycles,payload;", """    static long cycles,payload;
    static final boolean cold=Boolean.getBoolean("withdraw");"""),
            ('cancelled,stateCalls".split','cancelled,stateCalls,cells,put0,put1,pick0,pick1".split'),
            ("n==0 && e.inventory().quantity(0)==0","n==0 && (cold?e.depot.total(2):e.inventory().quantity(0))==0"),
            ("        if(n==rows.length) {","""        r[32]=e.depot.size();
        for(int i=0;i<4;i++) r[33+i]=e.depot.total(i);
        if(n==rows.length) {""")]})


class Server(qa.Server):
    def __exit__(self,*exc):
        q.Live.__exit__(self,*exc)
        if exc[0] is None:
            check("LIVE reply rejected" not in self.read(),"rejected")


def address(i,arm):
    lane=i%512
    bank=lane//16*16+lane%4
    slot=99_999_999-(0 if arm=="G" else (lane%16//4)*30_000_000)
    return f"{bank} {slot}"


FIXTURE=g.fixture


def setup(arm):
    yield from FIXTURE(1024)
    for i in range(512):
        yield f"chronon store {i} {address(i,arm)} 512"
        yield f"chronon mode {i+512} both"
        opposite="stone" if i%2 else "slate"
        yield f"chronon ship {i+512} {address(i,arm)} {opposite}"
        if i%4<2:
            x,y,z=g.dock(1024,i+512)
            yield f"setblock {x+1} {y-2} {z} minecraft:barrel"
            yield f"setblock {x+1} {y-1} {z} minecraft:hopper[facing=down]"


def record(s,path,j):
    world=s.home/"world"
    q.build.legacy.shared.snapshot(world,path,j)
    region=nbt.region((world/"region/r.0.0.mca").read_bytes())
    (path/(j+"-south.bin")).write_bytes(region[32])
    lines=re.findall(r"(?:LIVE (?:module=|tickHook=|ready |measured |reply (?:groups=|ports=))|"
                     r"Sprint completed|All dimensions are saved)[^\r\n]*",s.read())
    (path/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    (path/(j+".csv.gz")).write_bytes(gzip.compress((s.home/"factory.csv").read_bytes(),mtime=0))
    (path/(j+"-gc.txt")).write_text((s.home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")


def sample(home,path,j,port,cold):
    key=j+("Q" if cold else "I")
    print("Starting",key,flush=True)
    with Server(home,port,key,"-Xlog:gc:file=trial-gc.log:uptimenanos,tags","-Dwithdraw="+str(cold).lower()) as s:
        if cold:
            # No stock can leave during configuration. All 512 withdrawal ports were locked before stop.
            for start in (512,768):
                s.sync(*(f"chronon ship {i} {address(i,j[-1])} all" for i in range(start,start+256)))
        check("groups=128 copper=3712 probes=18816 overflow=false" in s.sync("chronon pipes"),"ready")
        s.sync("tick sprint 920t",OPEN)
        s.wait("LIVE measured 768",timeout=130)
        s.wait("Sprint completed")
        if not cold:
            for start in (512,768):
                s.sync(*(f"setblock {x} {y+1} {z} minecraft:redstone_block" for i in range(start,start+256)
                         for x,y,z in [g.dock(1024,i)]))
        s.sync("chronon","save-all flush")
    record(s,path,key)


def run(out,port,jobs):
    out.mkdir(parents=True,exist_ok=False)
    snapshots={}
    data=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root=Path(tmp)
        blank=root/"blank"
        server=q.build.install(blank,extra=instrument)
        vc,sdk=phase.native(root)
        shutil.copyfile(root/"counter.dll",blank/"counter.dll")
        server.update({"counter.dll":lab.digest(blank/"counter.dll"),"compiler":vc,"sdk":sdk})
        subprocess.run(q.invoke(blank,"--prepare"),check=True)
        for j in jobs:
            arm=j[-1]
            seed=root/arm
            if arm not in snapshots:
                shutil.copytree(blank,seed)
                with patch.multiple(g,Server=Server,fixture=lambda count,flat:setup(arm)):
                    g.plant(seed,1024,port)
                snapshots[arm]=lab.manifest(seed/"world")
            with tempfile.TemporaryDirectory(dir=root) as sub:
                home=Path(sub)/"depot"
                shutil.copytree(seed,home)
                check(lab.manifest(home/"world")==snapshots[arm],"snapshot")
                sample(home,out,j,port,False)
                sample(home,out,j,port,True)
    check(data==sources(),"source changed")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              os=platform.platform(),sources=data,server=server,flags=lab.FLAGS,jobs=jobs,
              snapshot=snapshots,port=port,files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument("output",type=Path)
    a.add_argument("--port",type=int,default=25591)
    a.add_argument("--pilot",action="store_true")
    args=a.parse_args()
    run(args.output,args.port,JOBS[:1] if args.pilot else JOBS)
