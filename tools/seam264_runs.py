"""Generate across an old-terrain region boundary on an isolated vanilla dedicated server."""
import argparse
import json
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import tempfile
import time
import zlib

import blank262_runs as b
import bitmap261_runs as p
import entity_nbt as nbt
from blank262_runs import lab,base,check

EXP=lab.ROOT/"experiments/264"
JAVA=EXP/"Seam.java"
DONOR=EXP.parent/"255/centres/1.bin"
JOBS=("plain","mixed","shadow")
GRID=[(x,z) for x in range(510,513) for z in range(3)]
FORCE="8160 0 8207 47"
PROP="""server-ip=127.0.0.1
server-port={}
online-mode=false
level-name=world
level-seed=1002026
level-type=minecraft:normal
generate-structures=false
sync-chunk-writes=true
view-distance=6
simulation-distance=6
"""


def sources():
    return {f.relative_to(lab.ROOT).as_posix():lab.digest(f) for f in
        (Path(__file__),JAVA,EXP/"Plan.md",DONOR,p.JAVA,b.JAVA,Path(nbt.__file__),Path(lab.__file__),Path(base.__file__))}


def record(mixed):
    raw=nbt.decode(DONOR.read_bytes())
    def integer(key,n):
        return b"\x03"+struct.pack(">H",len(key))+key+struct.pack(">i",n)
    for k,i,j in ((b"xPos",32,511),(b"zPos",0,1)):
        check(raw.count(integer(k,i))==1,"donor position")
        raw=raw.replace(integer(k,i),integer(k,j))
    if mixed:
        raw=raw[:3]+b"\x0a\x00\x0dblending_data"+integer(b"min_section",-4)+integer(b"max_section",20)+b"\0"+raw[3:]
    check((b"blending_data" in nbt.compound(raw))==mixed,"marker")
    data=zlib.compress(raw)
    return struct.pack(">I",len(data)+1)+b"\x02"+data


def install(world,blob):
    dst=world/"region/r.15.0.mca"
    check(not dst.exists() and not (world/"region/r.16.0.mca").exists(),"previously generated")
    buf=bytearray(8192)
    struct.pack_into(">I",buf,4*63,512+(len(blob)+4095)//4096)
    with dst.open("xb") as f:f.write(buf+blob+bytes(-len(blob)%4096))
    check(nbt.region(dst.read_bytes())=={63:blob},"single record")


def compile_agent(work):
    jar=work/"seam.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",base.EXPORT,
                        "-d",tmp,JAVA,b.JAVA,p.JAVA],check=True)
        base.jar(jar,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.Seam\r\n\r\n"})
    return jar


def server(home,seed,port,flags,stage):
    print(home.name,stage,flush=True)
    shutil.copyfile(seed/"eula.txt",home/"eula.txt")
    (home/"server.properties").write_text(PROP.format(port),encoding="ascii",newline="\n")
    cmd=[lab.BIN/"java","-Xms1G","-Xmx3G","-Dfile.encoding=UTF-8","--add-exports",base.EXPORT,
         *flags,"-cp",f"{seed}/lib/*","net.minecraft.server.Main","nogui"]
    log=home/(stage+".log")
    def read():
        return log.read_text(encoding="utf8",errors="replace")
    with log.open("wb") as f,subprocess.Popen(cmd,cwd=home,stdin=subprocess.PIPE,stdout=f,stderr=subprocess.STDOUT) as s:
        deadline=time.monotonic()+240
        def send(text):
            s.stdin.write((text+"\n").encode("ascii"))
            s.stdin.flush()
        def wait(token,repeat=None):
            while token not in read():
                check(time.monotonic()<deadline and s.poll() is None,str(log)+" waiting "+token)
                if repeat:send(repeat)
                time.sleep(.25)
        try:
            wait("Done (")
            if stage!="seed":
                send("forceload add "+FORCE)
                conditions=" ".join(f"if loaded {16*x} 64 {16*z}" for x,z in GRID)
                wait("[Server] GRID_OK","execute "+conditions+" run say GRID_OK")
                send("forceload remove "+FORCE)
            send("save-all flush")
            wait("Saved the game")
            send("stop")
            check(s.wait(timeout=160)==0,"shutdown")
        finally:
            if s.poll() is None:s.kill()
    text=read()
    check("All dimensions are saved" in text and "/ERROR]" not in text,"check "+str(log))
    return [v for v in ("Done (","[Server] GRID_OK","Saved the game","All dimensions are saved") if v in text]


def snapshot(world,out,j):
    chunks={x:nbt.region((world/f"region/r.{x}.0.mca").read_bytes()) for x in (15,16)}
    for x,z in GRID:(out/f"{j}-{x}-{z}.bin").write_bytes(chunks[x//32][x%32+32*z])


def run(out,work,seed,port):
    for path in (work,out):
        check(path.is_relative_to(lab.WORK.resolve()) and not path.exists(),"fresh paths under .local")
        path.mkdir(parents=True)
    check(seed.is_relative_to(lab.WORK.resolve()) and "eula=true" in (seed/"eula.txt").read_text(),"accepted runtime")
    jar=compile_agent(work)
    home=work/"base"
    home.mkdir()
    marks={"base":server(home,seed,port,[],"seed")}
    original=lab.manifest(home/"world")
    for j in JOBS:
        here=work/j
        world=here/"world"
        shutil.copytree(home/"world",world)
        check(lab.manifest(world)==original,"different starting world")
        blob=record(j!="plain")
        (out/f"{j}-input.bin").write_bytes(blob)
        install(world,blob)
        mode="S" if j=="shadow" else "B"
        marks[j]=server(here,seed,port,[f"-javaagent:{jar}={mode}"],"first")
        for name in p.LOG:p.base.record(here,out,j,name)
        (out/f"{j}-proof.csv").write_text((here/"proof.csv").read_text(),encoding="ascii",newline="\n")
        snapshot(world,out,j)
        if j=="shadow":
            marks["cold"]=server(here,seed,port,[],"cold")
            snapshot(world,out,"cold")
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
        port=port,marks=marks,original=original,sources=sources(),runtime=lab.manifest(seed/"lib"),
        agent=lab.digest(jar),files=lab.manifest(out))
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("output","work","seed"):parser.add_argument(name,type=Path)
    parser.add_argument("--port",type=int,default=25264)
    args=parser.parse_args()
    run(args.output.resolve(),args.work.resolve(),args.seed.resolve(),args.port)
