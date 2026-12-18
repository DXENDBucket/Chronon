"""Standalone Chronon demo controller. Only the Python standard library and a Java 21 runtime."""
import argparse
from contextlib import contextmanager
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import uuid

HOME=Path(__file__).resolve().parent


def require(ok,msg):
    if not ok:
        raise ValueError(msg)


# NBT_READER


def validate(home,world,step):
    # This contract belongs to the two-cell demo, never an arbitrary user's world.
    storage=world/"data/command_storage_chronon.dat"
    slots,signal,delay=json.loads((home/"expected.json").read_text(encoding="ascii"))[step]
    if step:
        data=compound(gzip.decompress(storage.read_bytes()))
        require(data[b"data"][1][b"contents"][1][b"shared"][1][b"phase"]==
                (4,step.to_bytes(8,"big")),"wrong phase")
    record=region((world/"region/r.0.0.mca").read_bytes())[0]
    root=compound(decode(record))
    def value(e,k):
        require(e[k][0]==3,"integer tag")
        return int.from_bytes(e[k][1],"big",signed=True)
    def pos(e):
        return tuple(value(e,k) for k in (b"x",b"y",b"z"))
    require(value(root,b"xPos")==value(root,b"zPos")==0,"wrong chunk")
    blocks=root[b"block_entities"][1][1]
    objects={pos(e):e for e in blocks}
    require(len(objects)==len(blocks)==9,"layout")
    for z in (4,10):
        for i,x in enumerate((2,5,8,11)):
            e=objects[x,4,z]
            ident=b"minecraft:cobblestone" if i<2 else b"minecraft:stone"
            n=slots[i]
            items=(9,(10,[{b"Slot":(1,b"\x00"),b"id":(8,ident),b"count":(3,n.to_bytes(4,"big"))}])) if n else (9,(0,[]))
            require(e[b"id"]==(8,b"minecraft:barrel") and e[b"Items"]==items,"wrong inventory")
    comp=objects[9,4,4]
    require(comp[b"id"]==(8,b"minecraft:comparator") and value(comp,b"OutputSignal")==signal,"wrong comparator")
    ticks=root[b"block_ticks"][1][1]
    require(len(ticks)==int(delay>0),"scheduled count")
    if delay:
        e,=ticks
        require(e[b"i"]==(8,b"minecraft:comparator") and pos(e)==(9,4,4) and value(e,b"t")==delay,"deadline")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def tree(folder):
    files={}
    for p in sorted(folder.rglob("*")):
        require(not p.is_symlink(),"link in snapshot")
        if p.is_file():
            files[p.relative_to(folder).as_posix()]=digest(p)
    return hashlib.sha256(json.dumps(files,sort_keys=True).encode()).hexdigest()


def verify(home):
    lock=json.loads((home/"install.json").read_text(encoding="utf8"))
    require(lock["format"]==1 and lock["version"]=="1.21.1","wrong runtime")
    for name,expected in lock["files"].items():
        file=home/name
        require(file.resolve().is_relative_to(home) and file.is_file() and digest(file)==expected,"changed "+name)
    mods={p.relative_to(home).as_posix() for p in (home/"mods").iterdir() if p.name.lower().endswith(".jar")}
    require(mods=={name for name in lock["files"] if name.startswith("mods/")},"unregistered mod")
    require("eula=true" in (home/"eula.txt").read_text().splitlines(),"missing local EULA acceptance")
    return lock


def current(home):
    pointer=home/"current.json"
    if not pointer.exists():
        require(not (home/"states").exists() or not any((home/"states").glob("*/committed.json")),
                "missing pointer, inspect snapshots")
        return None
    record=json.loads(pointer.read_text(encoding="ascii"))
    require(re.fullmatch("[0-9a-f]{32}",record["id"]) and 0<=record["step"]<=18,"bad generation")
    parent=home/"states"/record["id"]
    require(parent.resolve().is_relative_to(home) and
            json.loads((parent/"committed.json").read_text(encoding="ascii"))==record and
            tree(parent/"world")==record["sha256"],"damaged checkpoint")
    return record


def publish(home,dest,step,parent):
    state=dest/"world"
    require((state/"level.dat").is_file() and (state/"region/r.0.0.mca").is_file(),"missing world")
    validate(home,state,step)
    record=dict(id=dest.name,step=step,sha256=tree(state),parent=parent["id"] if parent else None)
    token=(json.dumps(record,sort_keys=True)+"\n").encode("ascii")
    pending=dest/"pending"
    for path in (dest/"committed.json",pending):
        with path.open("xb") as f:
            f.write(token)
            f.flush()
            os.fsync(f.fileno())
    require(current(home)==parent if parent else not (home/"current.json").exists(),"stale writer")
    os.replace(pending,home/"current.json")
    return record


@contextmanager
def exclusive(home):
    with (home/"writer.lock").open("a+b") as f:
        if os.name=="nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def launch(home,java,kind,start,end,parent,*,interrupt=False):
    # Each JVM opens a private generation. An interrupted save cannot change the selected world.
    dest=home/"states"/uuid.uuid4().hex
    dest.mkdir(parents=True)
    if parent:
        shutil.copytree(home/"states"/parent["id"]/"world",dest/"world")
        require(tree(dest/"world")==parent["sha256"],"copy")
    log=dest/"server.log"
    hook=kind=="advance"
    require(kind in ("seed","advance","inspect") and (not interrupt or hook),"launch mode")
    require((kind=="seed")== (parent is None) and (not parent or parent["step"]==start),"origin")
    require(not hook or 0<=start<end<=18,"advance")
    print(f"Chronon  {kind}  {start} -> {end}  {dest.name}",flush=True)
    arg="@chronon.args" if hook else "@vanilla.args"
    cmd=[java,arg,"--universe",dest.relative_to(home).as_posix()]
    # Restore the loopback lab configuration. Vanilla rewrites properties at startup.
    shutil.copyfile(home/"demo.properties",home/"server.properties")
    def read():
        return log.read_text(encoding="utf8",errors="replace")
    with log.open("wb") as stream,subprocess.Popen(cmd,cwd=home,stdin=subprocess.PIPE,
            stdout=stream,stderr=subprocess.STDOUT,text=True,encoding="ascii") as p:
        def wait(marker,limit=60):
            until=time.monotonic()+limit
            while marker not in read():
                if p.poll() is not None or time.monotonic()>until:
                    raise RuntimeError(f"missing {marker} in {log}\n{read()[-1400:]}")
                time.sleep(.08)
        def send(*commands):
            print(*commands,sep="\n",flush=True,file=p.stdin)
        try:
            wait("Done (",180)
            if hook:
                wait("CHRONON installed=3")
            send("tick freeze","say BARRIER_freeze")
            wait("BARRIER_freeze")
            if kind=="seed":
                send(*(home/"fixture.txt").read_text(encoding="ascii").splitlines(),"say BARRIER_placed")
                wait("BARRIER_placed")
            elif hook:
                send("chronon_arm","say BARRIER_arm")
                wait("BARRIER_arm")
                wait(f"SH arm={start} policy=C ",5)
                send(f"tick step {end-start}")
                wait(f"SH done={end} ")
            else:
                send("data get storage chronon:shared phase","data get block 9 4 4 OutputSignal","say BARRIER_inspect")
                wait("BARRIER_inspect")
            send("save-all flush","say BARRIER_saved")
            wait("BARRIER_saved",90)
            if interrupt:
                # Test harness only. This is our own disposable JVM, never the selected generation.
                p.kill()
                require(p.wait(timeout=30)!=0,"fault did not stop JVM")
            else:
                send("stop")
                require(p.wait(timeout=120)==0,"server failed to stop")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=30)
    (dest/"exit.txt").write_text(str(p.returncode),encoding="ascii")
    text=read()
    require(not any(s in text for s in ("/ERROR]","Failed to save","Unknown or incomplete command",
              "neoforged.","ModLauncher","Fabric Loader","Exception in thread")),"see "+str(log))
    shutdown=text.rsplit("BARRIER_saved",1)[1]
    require(("All dimensions are saved" in shutdown)==(not interrupt),"stop marker after save barrier")
    if hook:
        lines=re.findall(r"(?:CHRONON |SH |BARRIER_)[^\r\n]*",text)
        for marker in ("CHRONON modules=3","CHRONON tickHook=1","CHRONON comparatorHook=1","CHRONON installed=3"):
            require(lines.count(marker)==1,"startup "+marker)
        require([line for line in lines if line.startswith("CHRONON module=")]==
                ["CHRONON module=alpha.First","CHRONON module=bridge.Relay","CHRONON module=beta.Second"],"plan")
        require([int(s) for s in re.findall(r"SH done=(\d+) ",text)]==list(range(start+1,end+1)),"turn count")
        for line in lines:
            if line.startswith(("CHRONON module=","SH done=")): print(line,flush=True)
    if interrupt or kind=="inspect":
        validate(home,dest/"world",end)
        require(current(home)==parent,"selected world changed")
        return dest,parent
    result=publish(home,dest,end,parent)
    print(f"Saved  {result['step']}  {result['sha256']}",flush=True)
    return dest,result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    action=parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--until",type=int,choices=range(1,19))
    action.add_argument("--status",action="store_true")
    action.add_argument("--inspect",action="store_true",help="open a disposable vanilla copy of the completed demo")
    args=parser.parse_args()
    with exclusive(HOME):
        install=verify(HOME)
        java=Path(os.environ.get("JDK21",install["jdk"]))/"bin"/"java"
        parent=current(HOME)
        if args.status:
            print(json.dumps(parent,indent=2))
            return
        if args.inspect:
            require(parent and parent["step"]==18,"complete the 18 ticks first")
            dest,_=launch(HOME,java,"inspect",18,18,parent)
            print(dest/"server.log")
            return
        if parent is None:
            _,parent=launch(HOME,java,"seed",0,0,None)
        start=parent["step"]
        if start==args.until:
            print("Already saved at",start)
            return
        require(start<args.until,"refusing to rewind")
        launch(HOME,java,"advance",start,args.until,parent)


if __name__=="__main__":
    main()
