"""Paired scheduled tick queues in isolated copies of one Mojang 1.21.1 save."""
import argparse
import gzip
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from vanilla127_runs import b,check,digest,lab,PROPS

EXP=lab.ROOT/"experiments/215"
QUEUE=lab.ROOT/"chronon-loader/ticks/WaveQueue.java"
JAVA=[QUEUE,*sorted(EXP.glob("*.java"))]
JOBS=("0V","0W","1W","1V","2V","2W")
WARM,SAMPLE=128,256


def fixture():
    yield from lab.COMMANDS[:-1]
    yield "forceload add 0 0 47 31"
    yield "fill 0 -60 0 31 -45 31 minecraft:sand"
    yield "fill 0 -44 0 31 -40 31 minecraft:stone"
    yield "fill 1 -43 1 30 -40 30 minecraft:water"
    for y in range(0,16,4):
        yield f"fill 32 {y} 0 47 {y} 15 minecraft:observer[facing=up]"


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
            [*JAVA,Path(__file__),*[Path(__file__).with_name(m+".py")
                for m in ("vanilla127_build","vanilla127_runs","line48_runs","lab")]]}


def build(root):
    ref=json.loads((lab.ROOT/"experiments/162/runs/manifest.json").read_text())
    check(lab.digest(b.BUNDLE)==ref["bundle"] and lab.digest(b.MAPPINGS)==ref["mappings"],"Mojang files")
    version=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
    check('version "21' in version,"JDK 21")
    jars=b.unpack(root)
    check([lab.digest(p) for p in jars]==ref["libraries"],"Mojang classpath")
    host=root/"probe215.jar"
    cp=os.pathsep.join(map(str,jars))
    subprocess.run([lab.BIN/"javac","-J-Duser.language=en","-proc:none","-encoding","UTF-8","--add-exports",
                    b.EXPORT,"-d",root/"classes","-cp",cp,*JAVA],check=True)
    # javac can name the obfuscated classes only from the unnamed package.
    # Relocate only our own lab entry points after compilation. Never unpack,
    # re-sign or ship any class from the signed Minecraft server.
    for path in (root/"classes").glob("*.class"):
        data=path.read_bytes()
        name=path.stem.encode("ascii")
        def utf8(s):
            return b"\x01"+len(s).to_bytes(2,"big")+s
        check(data.count(utf8(name))==1 and data.count(name)==2,"unexpected class references "+path.stem)
        (path.parent/"chronon/ticks"/path.name).write_bytes(data.replace(utf8(name),utf8(b"chronon/ticks/"+name)))
        path.unlink()
    b.jar(host,root/"classes",{"META-INF/MANIFEST.MF":
        b"Manifest-Version: 1.0\r\nPremain-Class: chronon.ticks.Agent215\r\n\r\n"})
    meta=dict(java=version,os=platform.platform(),cpu=platform.processor(),sources=sources(),
              base="a4c001f",threads=os.cpu_count(),
              bundle=ref["bundle"],mappings=ref["mappings"],libraries=ref["libraries"],
              agent=lab.digest(host),flags=lab.FLAGS,commands=list(fixture()))
    return (jars,host),meta


def differential(root,built):
    jars,host=built
    cmd=[lab.BIN/"java","-cp",os.pathsep.join(map(str,[host,*jars])),"chronon.ticks.Check215"]
    proc=subprocess.run(cmd,cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,
                        encoding="utf8",errors="replace",timeout=90)
    if proc.returncode:
        raise RuntimeError(proc.stdout)
    trace=re.findall(r"CHECK215 chunks=\d+ levels=\d+ converted=\d+ replayed=\d+",proc.stdout)
    check(len(trace)==1,proc.stdout)
    print(trace[0],flush=True)
    return trace[0]


def server(root,built,job,seed,out,props,warm,sample):
    work=root/job
    work.mkdir()
    world=work/"world"
    if seed:
        shutil.copytree(seed,world)
        check(digest(world)==digest(seed),"restore "+job)
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(props,encoding="ascii",newline="\n")
    argv=[f"-Dwave={str(job.endswith('W')).lower()}",f"-Dwarm={warm}",f"-Dsample={sample}",
          *b.flags(*built,bool(seed))]
    (work/"args.txt").write_text("\n".join('"'+x.replace("\\","/")+'"' for x in argv),encoding="utf8")
    log=out/(job+".log")
    print("Launching",job,flush=True)
    with log.open("wb") as stream, subprocess.Popen([lab.BIN/"java","@args.txt"],cwd=work,
            stdin=subprocess.PIPE,stdout=stream,stderr=subprocess.STDOUT,text=True,encoding="ascii") as p:
        def read():
            return log.read_text(encoding="utf8",errors="replace")

        def wait(marker,limit=120):
            end=time.monotonic()+limit
            while marker not in read():
                if p.poll() is not None or time.monotonic()>end:
                    raise RuntimeError(f"{job} missing {marker} in {log}")
                time.sleep(.1)

        def send(*commands):
            print(*commands,sep="\n",file=p.stdin,flush=True)

        try:
            wait("Done (")
            if seed:
                send("tick sprint "+str(3*(warm+sample)+136))
                wait("FINISHED215 "+str(3*(warm+sample)))
            else:
                send(*fixture(),"say BUILT215")
                wait("BUILT215")
                time.sleep(2)
            send("save-all flush","stop")
            check(p.wait(timeout=90)==0,"exit "+job)
        finally:
            if p.poll() is None:
                p.kill()
    text=read()
    check("All dimensions are saved" in text and all(s not in text for s in
        ("/ERROR]","Failed to save","Unknown or incomplete command","neoforged.","ModLauncher","Fabric Loader")),
        "log "+job)
    hooks=re.findall(r"HOOK215 ([^\r\n]+)",text)
    required=["block","fluid","root","scheduled"] if seed else []
    if job.endswith("W"):
        required+=["heap()V","heap(Ljava/util/List;)V"]
    check(sorted(hooks)==sorted(required),f"hooks {hooks}")
    marks=re.findall(r"(?:HOOK215 |FINISHED215 |Successfully filled |Changed the block at |All dimensions are saved)[^\r\n]*",text)
    (out/(job+".txt")).write_text("\n".join(marks)+"\n",encoding="utf8",newline="\n")
    if seed:
        raw=(work/"rows.csv").read_bytes().replace(b"\r\n",b"\n")
        (out/(job+".csv.gz")).write_bytes(gzip.compress(raw,mtime=0))
    log.unlink()
    return world


def run(out,port,smoke=False):
    out=out.resolve()
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"accepted test host")
    out.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        root=Path(tmp)
        built,meta=build(root)
        meta["differential"]=differential(root,built)
        props=PROPS.replace("server-port=0",f"server-port={port}")
        jobs,w,n=(("0W",),8,16) if smoke else (JOBS,WARM,SAMPLE)
        seed=server(root,built,"seed",None,out,props,w,n)
        meta.update(properties=props,jobs=jobs,warm=w,sample=n,seed=digest(seed))
        for job in jobs:
            server(root,built,job,seed,out,props,w,n)
        meta["outputs"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2,sort_keys=True)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("out",type=Path)
    p.add_argument("--port",type=int,default=25593)
    p.add_argument("--smoke",action="store_true")
    args=p.parse_args()
    run(args.out,args.port,args.smoke)
