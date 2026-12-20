"""Cold restart four complete, normally stopped paid worlds, unmodified after collection."""
from contextlib import ExitStack
from pathlib import Path
import json
import re
import shutil
import subprocess
import tempfile
import time
import repeat270_runs as a
import service272_runs as b
from repeat270_runs import lab,base
from place266_report import brick

EXP=lab.ROOT/"experiments/273"
JOBS={"B0":(270,"0BM"),"E0":(270,"0EM"),"P0":(272,"0EM"),"P1":(272,"1EM")}
q=base.b.q
check=base.check
NAMES=("ChrononTest","ChrononTwo")


def sources():
    return a.sources()|b.sources()|q.build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
               for p in (Path(__file__),EXP/"Plan.md")}


def capture(world,out,key):
    q.build.legacy.shared.snapshot(world,out,key)
    region=q.nbt.region((world/"region/r.0.0.mca").read_bytes())
    (out/(key+"-south.bin")).write_bytes(region[32])
    for i in range(1,8):
        raw=q.nbt.region((world/f"region/r.{i}.0.mca").read_bytes())[0]
        (out/f"{key}-site{i}.bin").write_bytes(raw)
    files=sorted((world/"playerdata").glob("*.dat"))
    check(len(files)==2,"profiles")
    for i,src in enumerate(files):shutil.copyfile(src,out/f"{key}-player{i}.bin")


def trial(home,source,port,args,key,out,old):
    number,j=JOBS[key]
    world=home/"world"
    shutil.copytree(source/"world",world)
    check(lab.manifest(world)==lab.manifest(source/"world"),"copy changed")
    with tempfile.TemporaryDirectory(dir=home) as temp:
        capture(world,Path(temp),j)
        for f in Path(temp).iterdir():
            check((old/f.name).read_bytes()==f.read_bytes(),"wrong input "+f.name)
    (home/"prepared").write_text("Chronon live 1.21.1\n",encoding="ascii")
    mod=base.b.qa.runtime(home)
    mod.seal(home)
    mod.checked(home,True)
    mod.checked(home,False)
    with q.Live(home,port,"return") as s:
        with ExitStack() as stack:
            people={name:base.online.launch(stack,home,args,port,name) for name in NAMES}
            for name in NAMES:s.wait(name+" joined the game",timeout=120)
            for i in range(1,8):
                x=512*i
                pos=f"{x+11} -60 3"
                expected=brick((old/f"{j}-site{i}.bin").read_bytes())
                state="stone_bricks" if expected else "air"
                s.sync(f"tp ChrononTwo {x+10}.5 -60 3.5 0 39")
                tag=f"RETURN_{i}_{state}"
                for attempt in range(30):
                    time.sleep(.15)
                    reply=s.sync(f"execute if loaded {pos} if block {pos} minecraft:{state} run say {tag}")
                    if "[Server] "+tag in reply:break
                else:raise ValueError("missing "+tag)
            s.sync("chronon","save-all flush")
            check(all(not p.exited() for p in people.values()),"session ended")
        for name in NAMES:s.wait(name+" left the game")
    mod.checked(home,True)
    mod.checked(home,False)
    capture(world,out,key)
    lines=re.findall(r"(?:LIVE (?:module=|tickHook=|ready |reply ports=)|Chronon(?:Test|Two) (?:joined|left) the game|"
                     r"Teleported ChrononTwo to |\[Server\] RETURN_|All dimensions are saved)[^\r\n]*",s.read())
    (out/f"{key}.txt").write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    for name in NAMES:
        raw=(home/name/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        lines=re.findall(r"(?:Setting user: \w+|Connecting to 127\.0\.0\.1, \d+|Stopping!)",raw)
        (out/f"{key}-{name}.txt").write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return {name:p.info for name,p in people.items()}


def run(args):
    root=args.cache.resolve()
    out=args.output.resolve()
    state=root/"state.json"
    if not state.exists():
        check(not root.exists() and not out.exists(),"new directories required")
        root.mkdir(parents=True)
        out.mkdir(parents=True)
        install=q.build.install(root/"runtime")
        info=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
            java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
            server=install,port=args.port,sources=sources(),clients={},files={},worlds={})
        state.write_text(json.dumps(info),encoding="ascii")
    info=json.loads(state.read_text())
    check(info["sources"]==sources() and args.port==info["port"] and
          all(lab.digest(out/k)==v for k,v in info["files"].items()),"changed input")
    for key in args.jobs:
        if key in info["clients"]:continue
        number,j=JOBS[key]
        cache=args.first if number==270 else args.second
        folder=cache/"stopped"/j
        old=cache.with_name("results-"+cache.name)/"runs"
        check((old/"manifest.json").is_file(),"missing sibling results-"+cache.name)
        print("Reopen",key,time.strftime("%H:%M:%S"),flush=True)
        info["worlds"][key]=lab.manifest(folder/"world")
        with tempfile.TemporaryDirectory(dir=root,ignore_cleanup_errors=True) as temp:
            home=Path(temp)/"open"
            shutil.copytree(root/"runtime",home)
            try:
                info["clients"][key]=trial(home,folder,args.port,(args.minecraft,args.client,args.version),key,out,old)
            except BaseException:
                if (home/"return.log").exists():shutil.copyfile(home/"return.log",root/(key+"-failed.log"))
                raise
        info["files"]=lab.manifest(out)
        state.write_text(json.dumps(info),encoding="ascii")
    if set(info["clients"])==set(JOBS):
        (out/"manifest.json").write_text(json.dumps(info,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","first","second"):p.add_argument(arg,type=Path)
    p.add_argument("--port",type=int,default=25273)
    p.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    run(p.parse_args())
