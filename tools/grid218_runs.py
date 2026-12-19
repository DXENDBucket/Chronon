"""Cross a real LevelChunkTicks replacement with the independently packaged Demo 9 power grid."""
import argparse
import gzip
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
from unittest.mock import patch

import loader_runtime as runtime
import power216_runs as game
import loop214_runs as loop
from loop214_runs import lab,b,g,q,check,phase,modified

AUDIT=lab.ROOT/"experiments/218/Audit218.java"
JOBS="0V 0W 1W 1V 2V 2W 0O".split()


def sources():
    return loop.sources()|game.sources()|runtime.sources()|{
        "tools/grid218_runs.py":lab.digest(Path(__file__)),"experiments/218/Audit218.java":lab.digest(AUDIT)}


def supplier(i):
    return i//16*16+(i+4)%16


def setup():
    yield from b.setup("G")
    for i in range(512):
        yield f"chronon supply {i} {supplier(i)} {i}"


def instrument(paths,root):
    return modified([*loop.instrument(paths,root),AUDIT],root,{
        "Agent.java":[("        Loop.premain(jvm);","        Loop.premain(jvm);\n        jvm.addTransformer(new Audit218());")],
        "Power.java":[("        v[0]=MAGIC;", "        Probe.payload+=4L*v.length;\n        v[0]=MAGIC;"),
            ("        charge[source]-=cost;", """        Probe.draw=Probe.draw*1000003L+((i*8L+cost)*1024+source);
        charge[source]-=cost;""")],
        "Probe.java":[("    static long cycles,payload;", """    static long cycles,payload;
    static long draw,base,heaps,polls;"""),
            ("        payload=0;", """        payload=draw=0;
        Audit218.count=0;
        base=chronon.ticks.WaveQueue.completed;
        heaps=chronon.ticks.WaveQueue.converted;
        polls=chronon.ticks.WaveQueue.replayed;"""),
            ("        var r=rows[n++];","""        if(n==0) Audit218.epochMs=ManagementFactory.getRuntimeMXBean().getUptime()-(System.nanoTime()-start)/1000000;
        Audit218.size[n]=Audit218.count;
        var r=rows[n++];"""),
            ("    static void dump() {","    static void dump() {\n        Audit218.dump();"),
            ('pick0,pick1".split','pick0,pick1,burned,lit,cut,stored,enabled,waves,converted,replayed,draw".split'),
            ("        for(int i=0;i<4;i++) r[33+i]=e.depot.total(i);","""        for(int i=0;i<4;i++) r[33+i]=e.depot.total(i);
        var grid=ledger.grid;
        r[37]=grid.burned;
        r[38]=grid.lit;
        r[39]=grid.cut;
        r[40]=grid.stored();
        r[41]=e.checks==0?0:e.energyChecks;
        r[42]=chronon.ticks.WaveQueue.completed-base;
        r[43]=chronon.ticks.WaveQueue.converted-heaps;
        r[44]=chronon.ticks.WaveQueue.replayed-polls;
        r[45]=draw;""")]})


class Server(b.Server):
    def __init__(self,home,port,label,*opts,wave=False):
        self.wave=wave
        super().__init__(home,port,label,*opts,"-Dchronon.wave="+str(wave).lower(),"-Dtrace214=true")

    def __exit__(self,*exc):
        super().__exit__(*exc)
        if exc[0] is None:
            check(self.read().count("LIVE wave constructors=2")==int(self.wave),"replacement")


def seed_world(root,port):
    seed=root/"seed"
    with patch.dict(os.environ,JDK_JAVA_OPTIONS="--add-exports="+game.build.base.EXPORT):
        server=runtime.install(seed,extra=instrument)
    shutil.copyfile(loop.SITES,seed/"sites214.txt")
    vc,sdk=phase.native(root)
    shutil.copyfile(root/"counter.dll",seed/"counter.dll")
    server.update({"sites214.txt":lab.digest(loop.SITES),"counter.dll":lab.digest(seed/"counter.dll"),
                   "compiler":vc,"sdk":sdk})
    subprocess.run(q.invoke(seed,"--prepare"),check=True)
    with patch.multiple(g,Server=Server,fixture=lambda count,flat:setup()):
        g.plant(seed,1024,port)
    return dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
                os=platform.platform(),cpu=platform.processor(),sources=sources(),server=server,flags=lab.FLAGS,jobs=JOBS,
                snapshot=lab.manifest(seed/"world"),clients={},port=port,files={})


def key(j,cold):
    return j if cold and j.endswith("O") else j+("GQ" if cold else "GI")


def trial(home,out,j,args,port):
    result={}
    with patch.object(b,"Server",lambda *a:Server(*a,wave=j[-1]!="V")):
        for cold in (False,True):
            k=key(j,cold)
            online=k==j
            if online:
                result=loop.sample(home,out,j,port,args)
            else:
                b.sample(home,out,j+"G",port,cold)
                (out/(k+"-loop.csv.gz")).write_bytes(gzip.compress((home/"loop.csv").read_bytes(),mtime=0))
            log=(home/("trial.log" if online else k+".log")).read_text(encoding="utf8",errors="replace")
            lines=re.findall(r"(?:LIVE wave constructors=|LOOP measured |LOOP site )\d+",log)
            lines+=re.findall(r"AUDIT server block|AUDIT signal|CLOCK uptimeMs=\d+",log)
            (out/(k+"-callbacks.csv.gz")).write_bytes(gzip.compress((home/"callbacks.csv").read_bytes(),mtime=0))
            (out/(k+"-capture.txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return result


def run(out,root,args,port,jobs):
    root=root.resolve()
    state=root/"state.json"
    with patch.object(q,"ORDER",game.ORDER):
        if not state.exists():
            out.mkdir(parents=True,exist_ok=False)
            root.mkdir(parents=True,exist_ok=False)
            state.write_text(json.dumps(seed_world(root,port),indent=2),encoding="utf8")
        info=json.loads(state.read_text(encoding="utf8"))
        check(info["sources"]==sources() and info["jobs"]==JOBS and info["port"]==port,"trial")
        check(lab.manifest(out)==info["files"],"previous recordings")
        for j in jobs:
            check(j in JOBS,"job")
            if j in info["clients"]: continue
            print("Starting",j,flush=True)
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                home=Path(tmp)/"real"
                shutil.copytree(root/"seed",home)
                check(lab.manifest(home/"world")==info["snapshot"],"mismatched start")
                info["clients"][j]=trial(home,out,j,args,port)
            info["files"]=lab.manifest(out)
            state.write_text(json.dumps(info,indent=2),encoding="utf8")
            import grid218_report as verify
            for cold in (False,True): verify.one(out,j,cold)
    if len(info["clients"])<len(JOBS): return
    check(info["sources"]==sources(),"changed inputs")
    (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for label in ("output","cache","minecraft","client","version"):
        parser.add_argument(label,type=Path)
    parser.add_argument("--port",type=int,default=25596)
    parser.add_argument("--jobs",nargs="*",default=JOBS)
    a=parser.parse_args()
    run(a.output,a.cache,(a.minecraft,a.client,a.version),a.port,a.jobs)
