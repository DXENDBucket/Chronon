"""Scale the playable copper factory in disposable, verified copies of one world per size."""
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
import network202_runs as n
import phase200_runs as phase
from network202_runs import build,lab,check,client,qa,nbt
from factory198_runs import modified

EXP=lab.ROOT/"experiments/206"
PROBE=EXP/"Probe.java"
JOBS=[f"{count}-{i}{mode}" for count in (64,512,1024) for i,order in enumerate(("SPO","POS","OSP"))
      for mode in (order if count==1024 else "S")]


def sources():
    return n.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                       (PROBE,Path(__file__),Path(phase.__file__),phase.C,Path(phase.prev.bound192_runs.__file__))}


def instrument(paths,root):
    return [*modified(paths,root,{
        "Agent.java":[("        start=System.nanoTime();","        Probe.begin();\n        start=System.nanoTime();"),
            ("        engine.tick();\n        append(System.nanoTime()-start);","""        long mid=System.nanoTime();
        engine.tick();
        long end=System.nanoTime();
        append(end-start);
        Probe.end(engine,start,mid,end);""")],
        "Ledger.java":[("    int records()", "    long quantity(int i) { return totals[i]; }\n    int records()"),
                       ("        v[0]=MAGIC;", "        Probe.payload+=4L*v.length;\n        v[0]=MAGIC;")],
        "Layout.java":[("        v[0]=MAGIC;", "        Probe.payload+=4L*v.length;\n        v[0]=MAGIC;")],
        "Adapter.java":[("    int players()", """    private final Method tasks=lookup("getPendingTasksCount");
    int queue() { return (int)call(tasks,server); }
    int players()""")],
        "Engine.java":[("    private final Adapter game;", "    final Adapter game;"),
                       ("    private final Trunks trunks=", "    final Trunks trunks="),
                       ("    private int cancelled,", "    int cancelled,"),
                       ("    void tick() {","""    long checks,fold,topology,stateCalls;
    Ledger inventory() { return b; }
    long time() { return last; }
    int queue() { return game.queue(); }
    void tick() {
        stateCalls=checks=fold=0;"""),
            ("        String target=game.state(ports[id]);","        stateCalls++;\n        String target=game.state(ports[id]);"),
            ("        if(time%8!=0) return;\n        trunks.scan(layout,game);","""        if(time%8!=0) return;
        long start=System.nanoTime();
        trunks.scan(layout,game);
        topology=System.nanoTime()-start;"""),
            ("            String state=game.state(port);","            stateCalls++;\n            String state=game.state(port);"),
            ("            if(trace) System.out.println(","""            checks++;
            fold=fold*1000003L+31L*(31L*(31L*i+id)+out)+in+1009L*before+1013L*b.held(id);
            if(trace) System.out.println(""")]}),PROBE]


def dock(count,i,flat=False):
    lane=i%(count//2)
    return (1+4*(lane%4),1+5*(lane//16)+(0 if flat else 2*(lane%2)),1+4*((lane//4)%4)+16*int(i>=count//2))


def fixture(count,flat=False):
    for i in range(4):
        yield f"chronon unbind {i}"
    for floor in range(count//32):
        for x in (1,5,9,13):
            height=5*floor+(0 if flat else 2*((x//4)%2))
            yield f"fill {x} {height} 1 {x} {height} 29 minecraft:waxed_copper_block"
    for i in range(count):
        x,y,z=dock(count,i,flat)
        fuel=i>=count//2
        raw="coal" if fuel else ("cobbled_deepslate" if i%2 else "cobblestone")
        yield f"setblock {x} {y+1} {z} minecraft:redstone_block"
        yield f"setblock {x} {y} {z} minecraft:gold_block"
        yield f"setblock {x-1} {y} {z} minecraft:barrel"
        yield f"setblock {x+1} {y} {z} minecraft:barrel"
        yield f"setblock {x+2} {y-1} {z} minecraft:stone"
        yield f"setblock {x+2} {y} {z} minecraft:comparator[facing=west]"
        if not fuel and i%4<2:
            yield f"setblock {x+1} {y-2} {z} minecraft:barrel"
            yield f"setblock {x+1} {y-1} {z} minecraft:hopper[facing=down]"
        for slot,size in enumerate((64,16)):
            yield f"item replace block {x-1} {y} {z} container.{slot} with minecraft:{raw} {size}"
        yield f"chronon bind {i} {x} {y} {z}"
        if fuel:
            yield f"chronon route {i} {i-count//2}"
            yield f"chronon mode {i} in"


class Server(qa.Server):
    def __exit__(self,*exc):
        n.Live.__exit__(self,*exc)
        if exc[0] is None:
            check("LIVE reply rejected" not in self.read(),"rejected")


def plant(seed,count,port,flat=False):
    with Server(seed,port,"fixture") as s:
        s.sync("forceload add -16 -16 31 47","gamerule commandModificationBlockLimit 100000")
        time.sleep(1.6)
        commands=list(fixture(count,flat))
        for i in range(0,len(commands),360):
            s.sync(*commands[i:i+360])
        s.sync("chronon","chronon pipes","save-all flush")
        check(f"ports={count} in=0,0,0 out=0,0" in s.read() and s.read().count("LIVE reply bound=")==count,
              "build "+s.read()[-700:])


def sample(home,out,j,port,args):
    count=int(j.split("-")[0])
    online=j.endswith("O")
    sprint=j.endswith("S")
    def measure(s):
        s.sync(*(["tick sprint 920t"] if sprint else []),
               f"fill 1 2 1 13 {count//32*5-1} 29 minecraft:air replace minecraft:redstone_block")
        s.wait("LIVE measured 768",timeout=130)
        if sprint: s.wait("Sprint completed")
        s.sync("chronon","save-all flush")
    info=None
    with Server(home,port,"trial","-Xlog:gc:file=trial-gc.log:uptimenanos,tags") as s:
        expected=f"groups={count//8} copper={count//8*29} probes={count//8*147} overflow=false"
        for _ in range(60):
            if expected in s.sync("chronon pipes"): break
            time.sleep(.1)
        else: raise RuntimeError("topology not ready")
        if online:
            with patch.object(client,"VERSION",n.VERSION),client.Client(home/"player",*args,port) as c:
                s.wait("ChrononTest joined the game",timeout=160)
                time.sleep(4)
                n.issue(s,c,"port 0","#0 @ 1,1,1")
                measure(s)
            s.wait("ChrononTest left the game")
            info=c.info
            log=(home/"player/logs/latest.log").read_text(encoding="utf8",errors="replace")
            player=re.findall(r"(?:Setting user: ChrononTest|Connecting to 127\.0\.0\.1, \d+|\[Chronon\] #0 [^\r\n]+|Stopping!)",log)
            (out/(j+"-client.txt")).write_text("\n".join(player)+"\n",encoding="ascii",newline="\n")
        else:
            measure(s)
    lines=re.findall(r"(?:LIVE (?:module=|tickHook=|ready |measured |reply )|Sprint completed|"
                     r"ChrononTest (?:joined|left) the game|All dimensions are saved)[^\r\n]*",s.read())
    (out/(j+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"factory.csv").read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    build.legacy.shared.snapshot(home/"world",out,j)
    region=nbt.region((home/"world/region/r.0.0.mca").read_bytes())
    (out/(j+"-south.bin")).write_bytes(region[32])
    return info


def run(out,mc,jar,version,port,flat=False):
    out.mkdir(parents=True,exist_ok=False)
    clients={}
    snapshots={}
    sources_at_start=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root=Path(tmp)
        blank=root/"blank"
        server=build.install(blank,extra=instrument)
        vc,sdk=phase.native(root)
        shutil.copyfile(root/"counter.dll",blank/"counter.dll")
        server.update({"counter.dll":lab.digest(blank/"counter.dll"),"compiler":vc,"sdk":sdk})
        subprocess.run(n.invoke(blank,"--prepare"),check=True)
        for j in (JOBS[:1] if flat else JOBS):
            size=j.split("-")[0]
            seed=root/size
            if size not in snapshots:
                print("Building",size,flush=True)
                shutil.copytree(blank,seed)
                plant(seed,int(size),port,flat)
                snapshots[size]=lab.manifest(seed/"world")
            print("Starting",j,flush=True)
            with tempfile.TemporaryDirectory(dir=root) as sub:
                home=Path(sub)/"grid"
                shutil.copytree(seed,home)
                check(lab.manifest(home/"world")==snapshots[size],"snapshot")
                info=sample(home,out,j,port,(mc,jar,version))
                if info: clients[j]=info
                import grid206_report as report
                if flat:
                    report.coupled(out)
                    return
                report.one(out,j)
    check(sources()==sources_at_start,"changed sources")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              os=platform.platform(),sources=sources(),server=server,flags=lab.FLAGS,jobs=JOBS,
              snapshot=snapshots,port=port,clients=clients,files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--port",type=int,default=25588)
    p.add_argument('--flat',action='store_true',help='reproduce comparator feedback in the first 64-port layout')
    a=p.parse_args()
    run(a.output,a.minecraft,a.client,a.version,a.port,a.flat)
