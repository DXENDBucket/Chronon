"""Replay the paid 212 warehouse at normal cadence with no client, a title screen, and active players."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile
from unittest.mock import patch
import bin212_runs as b
import visible207_runs as online
from bin212_runs import lab,phase,check,modified,q,g

EXP=lab.ROOT/"experiments/213"
JOBS=[str(i)+a for i,order in enumerate(("OBCS","CSOB","SBCO")) for a in order]
COMMAND="stock 0 99999999"
REPLY="bank=0 slot=99999999 stone,slate,cap="


def sources():
    return b.sources()|online.sources()|{"tools/traffic213_runs.py":lab.digest(Path(__file__))}


def instrument(paths,root):
    return modified(b.instrument(paths,root),root,{
        "Engine.java":[('            return answer(c.getSource(),"bank="+id',
                        '''            long queryStart=System.nanoTime();
            int code=answer(c.getSource(),"bank="+id'''),
                       ("+depot.balance(id,key));",''' +depot.balance(id,key));
            long elapsed=System.nanoTime()-queryStart;
            System.out.println("REQUEST "+last+" "+Probe.n+" "+elapsed+" "+Probe.frame);
            return code;''')],
        "Probe.java":[("        if(n==rows.length || n==0","        frame=false;\n        if(n==rows.length || n==0"),
            ("    static void begin() {","""    static int warm;
    static boolean frame;
    static void begin() {
        frame=true;
        if(++warm==520) System.out.println("READY 520");""")]})


def sample(home,out,j,port,args):
    a=j[-1]
    with b.Server(home,port,"trial","-Dwithdraw=true","-Xlog:gc:file=trial-gc.log:uptimenanos,tags") as s:
        for start in (512,768):
            s.sync(*(f"chronon ship {i} {b.address(i,'G')} all" for i in range(start,start+256)))
        with ExitStack() as stack:
            people=online.attach(stack,s,args,"N" if a=="O" else "B" if a=="S" else a)
            if a=="O":
                c=people["ChrononTest"]
                g.n.issue(s,c,COMMAND,REPLY+"320,0,512")
            s.wait("READY 520",timeout=95)
            s.sync(*(["tick sprint 920t"] if a=="S" else []),b.OPEN)
            if a=="O":
                for _ in range(24):
                    g.n.issue(s,c,COMMAND,REPLY)
            s.wait("LIVE measured 768",timeout=120)
            if a=="S": s.wait("Sprint completed")
            if a=="O": g.n.issue(s,c,COMMAND,REPLY+"0,0,0")
            for c in people.values(): check(not c.exited(),"closed")
            s.sync("chronon","save-all flush")
        if a=="O": s.wait("ChrononTest left the game")
    b.record(s,out,j)
    lines=re.findall(r"(?:READY 520|REQUEST |LIVE (?:measured |reply bank=)|"
                     r"ChrononTest (?:joined|left) the game|Teleported ChrononTest to )[^\r\n]*",s.read())
    (out/(j+"-timing.txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    for who in people:
        log=(home/who/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        receipts=re.findall(r"(?:Setting user: \w+|Connecting to 127\.0\.0\.1, \d+|"
                            r"\[Chronon\] bank=\d+ slot=\d+ stone,slate,cap=\d+,\d+,\d+|Stopping!)",log)
        (out/(j+"-client.txt")).write_text("\n".join(receipts)+"\n",encoding="ascii",newline="\n")
    return {who:c.info for who,c in people.items()}


def seed_world(root,out,port):
    seed=root/"seed"
    server=q.build.install(seed,extra=instrument)
    vc,sdk=phase.native(root)
    shutil.copyfile(root/"counter.dll",seed/"counter.dll")
    server.update({"counter.dll":lab.digest(seed/"counter.dll"),"compiler":vc,"sdk":sdk})
    subprocess.run(q.invoke(seed,"--prepare"),check=True)
    with patch.multiple(g,Server=b.Server,fixture=lambda count,flat:b.setup("G")):
        g.plant(seed,1024,port)
    b.sample(seed,out,"seedG",port,False)
    return dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
                os=platform.platform(),sources=sources(),server=server,flags=lab.FLAGS,jobs=JOBS,
                snapshot=lab.manifest(seed/"world"),clients={},port=port,files=lab.manifest(out))


def run(out,root,args,port):
    root=root.resolve()
    state=root/"state.json"
    if not state.exists():
        out.mkdir(parents=True,exist_ok=False)
        root.mkdir(parents=True,exist_ok=False)
        info=seed_world(root,out,port)
        state.write_text(json.dumps(info,indent=2),encoding="utf8")
    info=json.loads(state.read_text(encoding="utf8"))
    check(info["sources"]==sources() and info["jobs"]==JOBS and info["port"]==port,"trial")
    check(all(lab.digest(out/k)==v for k,v in info["files"].items()),"previous recordings")
    import traffic213_report as verify
    verify.seed(out)
    for j in JOBS:
        if j in info["clients"]:
            continue
        print("Starting",j,flush=True)
        with tempfile.TemporaryDirectory(dir=root) as tmp:
            home=Path(tmp)/"real"
            shutil.copytree(root/"seed",home)
            check(lab.manifest(home/"world")==info["snapshot"],"mismatched start")
            info["clients"][j]=sample(home,out,j,port,args)
        info["files"]=lab.manifest(out)
        state.write_text(json.dumps(info,indent=2),encoding="utf8")
        verify.one(out,j)
    check(info["sources"]==sources(),"changed inputs")
    (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("output","cache","minecraft","client","version"):
        p.add_argument(key,type=Path)
    p.add_argument("--port",type=int,default=25592)
    a=p.parse_args()
    run(a.output,a.cache,(a.minecraft,a.client,a.version),a.port)
