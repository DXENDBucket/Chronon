"""Measure complete tick-to-tick intervals including work in the pacing loop."""
import gzip
import os
import traffic213_runs as t
import line205_runs as jfr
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

EXP=lab.ROOT/"experiments/214"
JAVA=EXP/"Loop.java"
SITES=EXP/"sites.txt"
JOBS="0S 0A 0B 0N 0O 0C 0M 1O 1N 1B 1A 2A 2B 2N 2O 0J".split()
COMMAND="stock 0 99999999"
REPLY="bank=0 slot=99999999 stone,slate,cap="


def sources():
    return t.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                        for p in (JAVA,SITES,jfr.EVENTS,Path(__file__))}


def instrument(paths,root):
    files=t.instrument(paths,root)
    return [*modified([*files,jfr.EVENTS],root,{
        "Agent.java":[("        jvm.addTransformer(new Agent());","        Loop.premain(jvm);\n        jvm.addTransformer(new Agent());")],
        "Events.java":[('"GCPhasePause","SafepointBegin"','"GCPhasePause","SafepointBegin","Compilation"'),
            ('if(kind.equals("jdk.GCPhasePause")','if(kind.equals("jdk.Compilation") || kind.equals("jdk.GCPhasePause")'),
            ('if(!type.equals("GCPhasePause")','if(!type.equals("Compilation") && !type.equals("GCPhasePause")')],
        "Probe.java":[("        frame=true;","        Loop.step();\n        frame=true;"),
            ("        frame=false;","""        frame=false;
        Loop.finished(n+(n<rows.length && (n!=0 || (cold?e.depot.total(2):e.inventory().quantity(0))!=0)?1:0),mid,stop);"""),
            ('        if(n==rows.length) {','    }\n    static void dump() {\n        if(n==rows.length) {')]}),JAVA]


def sample(home,out,j,port,args):
    a=j[-1]
    with b.Server(home,port,"trial","-Dwithdraw=true","-Dtrace214="+str(a!="A").lower(),
                  "-Devents205="+str(a=="J").lower(),"-Xlog:gc:file=trial-gc.log:uptimenanos,tags") as s:
        for start in (512,768):
            s.sync(*(f"chronon ship {i} {b.address(i,'G')} all" for i in range(start,start+256)))
        with ExitStack() as stack:
            people=online.attach(stack,s,args,"N" if a=="O" else "B" if a in "SJA" else a)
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
        for who in people:
            if who!="Menu": s.wait(who+" left the game")
    b.record(s,out,j)
    check("LOOP measured 768" in s.read(),"measurement")
    for name,suffix in [("loop","-loop")]+([("intervals","-jfr")] if a=="J" else []):
        data=(home/(name+".csv")).read_bytes()
        (out/(j+suffix+".csv.gz")).write_bytes(gzip.compress(data,mtime=0))
    ids=re.findall(r"LOOP site (\d+)",s.read())
    (out/(j+"-hooks.txt")).write_text(" ".join(ids)+"\n",encoding="ascii",newline="\n")
    lines=re.findall(r"(?:READY 520|REQUEST |LIVE (?:measured |reply bank=)|"
                     r"Chronon(?:Test|Two) (?:joined|left) the game|Teleported Chronon(?:Test|Two) to )[^\r\n]*",s.read())
    (out/(j+"-timing.txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    for who in people:
        log=(home/who/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        receipts=re.findall(r"(?:Setting user: \w+|Connecting to 127\.0\.0\.1, \d+|"
                            r"\[Chronon\] bank=\d+ slot=\d+ stone,slate,cap=\d+,\d+,\d+|Stopping!)",log)
        (out/(j+"-"+who+".txt")).write_text("\n".join(receipts)+"\n",encoding="ascii",newline="\n")
    return {who:c.info for who,c in people.items()}


def seed_world(root,out,port):
    seed=root/"seed"
    with patch.dict(os.environ,JDK_JAVA_OPTIONS="--add-exports="+q.build.base.EXPORT):
        server=q.build.install(seed,extra=instrument)
    shutil.copyfile(SITES,seed/"sites214.txt")
    server["sites214.txt"]=lab.digest(SITES)
    vc,sdk=phase.native(root)
    shutil.copyfile(root/"counter.dll",seed/"counter.dll")
    server.update({"counter.dll":lab.digest(seed/"counter.dll"),"compiler":vc,"sdk":sdk})
    subprocess.run(q.invoke(seed,"--prepare"),check=True)
    with patch.multiple(g,Server=b.Server,fixture=lambda count,flat:b.setup("G")):
        g.plant(seed,1024,port)
    b.sample(seed,out,"seedG",port,False)
    return dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
                os=platform.platform(),cpu=platform.processor(),sources=sources(),server=server,flags=lab.FLAGS,jobs=JOBS,
                snapshot=lab.manifest(seed/"world"),clients={},port=port,files=lab.manifest(out))


def run(out,root,args,port,jobs):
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
    for j in jobs:
        check(j in JOBS,"job")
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
        import loop214_report as current
        current.one(out,j)
    if len(info["clients"])<len(JOBS): return
    check(info["sources"]==sources(),"changed inputs")
    (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("output","cache","minecraft","client","version"):
        p.add_argument(key,type=Path)
    p.add_argument("--port",type=int,default=25595)
    p.add_argument("--jobs",nargs="*",default=JOBS)
    a=p.parse_args()
    run(a.output,a.cache,(a.minecraft,a.client,a.version),a.port,a.jobs)
