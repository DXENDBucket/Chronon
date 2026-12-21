"""Cold reopen #292 with the original server, then walk across a boundary and build once more."""
from contextlib import ExitStack
from pathlib import Path
import argparse
import json
import platform
import re
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch
import keep292_runs as previous
from revision290_report import mask
from return273_runs import base,lab,q,check,NAMES,capture
import return273_runs as prior
from visit255_runs import build
from return273_report import backpack
import qa_pointer

EXP=lab.ROOT/"experiments/293"
JAVA=EXP/"Walk.java"
JOBS={"C0":"0BM","C1":"1BM","O0":"6BM","O1":"7BM"}


def sources():
    return previous.sources()|prior.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
              for p in (Path(__file__),EXP/"Plan.md",JAVA,Path(prior.__file__))}


def agent(work):
    jar=work/"walk.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",build.EXPORT,
                        "-d",tmp,JAVA],check=True)
        build.jar(jar,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.walk.Walk\r\n\r\n"})
    return jar


def ready(s,conditions,key):
    for _ in range(80):
        reply=s.sync(f"execute {conditions} run say {key}")
        if "[Server] "+key in reply:return
        check("ChrononTwo left the game" not in s.read(),"movement client disconnected")
        time.sleep(.1)
    raise RuntimeError("server missing "+key)


def walk(s,home):
    # Both inputs and use run inside the second isolated QA process only.
    s.sync("item replace entity ChrononTwo weapon.offhand with minecraft:stone_bricks 1")
    time.sleep(1.2)
    (home/"walk").touch()
    ready(s,"if entity @a[name=ChrononTwo,x=3594,y=-60,z=17,dx=0,dy=1,dz=1]","WALK_OVER")
    (home/"back").touch()
    ready(s,"if entity @a[name=ChrononTwo,x=3594,y=-60,z=6,dx=0,dy=1,dz=0]","WALK_BACK")
    (home/"build").touch()
    ready(s,"if block 3595 -60 6 minecraft:stone_bricks","WALK_BUILT")


def confirm(s,i,expected):
    x=512*i
    s.sync(f"tp ChrononTwo {x+10}.5 -60 3.5 0 39")
    conditions=f"if loaded {x+11} -60 3"
    for z in (3,4,6):
        block="stone_bricks" if expected&(1<<(z-3)) else "air"
        conditions+=f" if block {x+11} -60 {z} minecraft:{block}"
    ready(s,conditions,f"RETURN_{i}_{expected}")


def trial(home,source,port,args,key,out,old,jar):
    j=JOBS[key]
    world=home/"world"
    shutil.copytree(source/"world",world)
    check(lab.manifest(world)==lab.manifest(source/"world"),"copy changed")
    with tempfile.TemporaryDirectory(dir=home) as temp:
        capture(world,Path(temp),j)
        for f in Path(temp).iterdir():
            check((old/f.name).read_bytes()==f.read_bytes(),"wrong input "+f.name)
    for i in range(2):
        slots=backpack(old/f"{j}-player{i}.bin")[1][1][1]
        check(all(slot[b"Slot"][1]!=b"\x96" for slot in slots),"occupied offhand")
    (home/"prepared").write_text("Chronon live 1.21.1\n",encoding="ascii")
    mod=base.b.qa.runtime(home)
    mod.seal(home)
    mod.checked(home,True)
    mod.checked(home,False)
    runtime=base.online.client.runtime
    def client(folder,*params):
        cmd,info=runtime(folder,*params)
        if folder.name=="ChrononTwo":
            opt=subprocess.list2cmdline(["--add-exports="+build.EXPORT,"-javaagent:"+str(jar)+"="+str(home)])
            cmd=cmd.replace("-Xmx2G","-Xmx2G "+opt)
        return cmd,info
    with q.Live(home,port,"return") as s:
        with ExitStack() as stack,patch.object(base.online.client,"runtime",client):
            people={name:base.online.launch(stack,home,args,port,name) for name in NAMES}
            for name in NAMES:s.wait(name+" joined the game",timeout=120)
            for i in range(1,8):
                confirm(s,i,mask((old/f"{j}-site{i}.bin").read_bytes()))
            walk(s,home)
            s.sync("chronon","save-all flush")
            check(all(not p.exited() for p in people.values()),"session ended")
        for name in NAMES:s.wait(name+" left the game")
    mod.checked(home,True)
    mod.checked(home,False)
    capture(world,out,key)
    lines=re.findall(r"(?:LIVE (?:module=|tickHook=|ready |reply ports=)|Chronon(?:Test|Two) (?:joined|left) the game|"
               r"Teleported ChrononTwo to |Replaced a slot on ChrononTwo|\[Server\] (?:RETURN_|WALK_)|All dimensions are saved)[^\r\n]*",s.read())
    (out/f"{key}.txt").write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    (out/f"{key}-path.csv").write_text((home/"path.csv").read_text(),encoding="ascii",newline="\n")
    for name in NAMES:
        raw=(home/name/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        lines=re.findall(r"(?:Setting user: \w+|Connecting to 127\.0\.0\.1, \d+|Stopping!)",raw)
        (out/f"{key}-{name}.txt").write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
        qa_pointer.receipt(home/name)
        shutil.copyfile(home/name/"qa-pointer.csv",out/f"{key}-{name}-cursor.csv")
    return {name:p.info for name,p in people.items()}


def run(args):
    root=args.cache.resolve()
    out=args.output.resolve()
    state=root/"state.json"
    old=args.input.with_name("results-"+args.input.name).resolve()/"runs"
    check((old/"manifest.json").is_file(),"missing paired records")
    if not state.exists():
        check(not root.exists() and not out.exists(),"new directories required")
        root.mkdir(parents=True)
        out.mkdir(parents=True)
        install=q.build.install(root/"runtime")
        info=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
            os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
            server=install,port=args.port,sources=sources(),clients={},files={},worlds={},agent=lab.digest(agent(root)))
        state.write_text(json.dumps(info,indent=2)+"\n",encoding="ascii",newline="\n")
    info=json.loads(state.read_text())
    jar=root/"walk.jar"
    check(info["sources"]==sources() and lab.digest(jar)==info["agent"] and info["port"]==args.port and
          all(lab.digest(out/k)==v for k,v in info["files"].items()),"inputs changed")
    for key in args.jobs:
        if key in info["clients"]:continue
        folder=args.input.resolve()/"stopped"/JOBS[key]
        print("Walk",key,time.strftime("%H:%M:%S"),flush=True)
        info["worlds"][key]=lab.manifest(folder/"world")
        with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as temp:
            home=Path(temp)/"open"
            shutil.copytree(root/"runtime",home)
            try:
                info["clients"][key]=trial(home,folder,args.port,(args.minecraft,args.client,args.version),key,out,old,jar)
            except BaseException:
                for f in [home/"path.csv",home/"return.log",home/"ChrononTwo/logs/latest.log"]:
                    if f.is_file():shutil.copyfile(f,root/(key+"-failed-"+f.name))
                raise
        info["files"]=lab.manifest(out)
        state.with_suffix(".tmp").write_text(json.dumps(info,indent=2)+"\n",encoding="ascii",newline="\n")
        state.with_suffix(".tmp").replace(state)
    if set(info["clients"])==set(JOBS):
        check(info["sources"]==sources(),"changed input")
        (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):parser.add_argument(arg,type=Path)
    parser.add_argument("--port",type=int,default=25293)
    parser.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    qa_pointer.agent()
    run(parser.parse_args())
