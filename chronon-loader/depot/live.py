"""Chronon live server. Launch from any working directory. The listener stays on IPv4 loopback."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sys
import subprocess
import time

HOME=Path(__file__).resolve().parent


def require(ok,message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def verify(home):
    lock=json.loads((home/"install.json").read_text(encoding="utf8"))
    require(lock["format"]==8 and lock["version"]=="1.21.1","wrong server version")
    for name,sha in lock["files"].items():
        p=home/name
        require(p.resolve().is_relative_to(home) and p.is_file() and digest(p)==sha,"changed install file "+name)
    mods={p.relative_to(home).as_posix() for p in (home/"mods").iterdir() if p.suffix.lower()==".jar"}
    require(mods=={k for k in lock["files"] if k.startswith("mods/")},"unexpected mod")
    require("eula=true" in (home/"eula.txt").read_text().splitlines(),"missing local acceptance")
    return lock


@contextmanager
def exclusive(home):
    with (home/"live.lock").open("a+b") as f:
        if os.name=="nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield


def properties(home,port):
    require(0<=port<=65535,"invalid port")
    raw=(home/"default.properties").read_text(encoding="ascii")
    require(raw.count("server-port=0")==1 and "server-ip=127.0.0.1\n" in raw,"loopback required")
    (home/"server.properties").write_text(raw.replace("server-port=0","server-port="+str(port)),
                                          encoding="ascii",newline="\n")


def prepare(home,java):
    world=home/"world"
    if (home/"prepared").exists():
        require((world/"level.dat").is_file() and (world/"region/r.0.0.mca").is_file(),"missing workshop")
        return
    require(not world.exists(),"refusing to build over a pre-existing world")
    print("Chronon / Preparing a new local workshop. This runs once.",flush=True)
    properties(home,0)
    log=home/"prepare.log"
    with log.open("wb") as output,subprocess.Popen([java,"@seed.args"],cwd=home,stdin=subprocess.PIPE,
            stdout=output,stderr=subprocess.STDOUT,text=True,encoding="ascii") as p:
        def read():
            return log.read_text(encoding="utf8",errors="replace")
        def wait(marker):
            until=time.monotonic()+180
            while marker not in read():
                if p.poll() is not None or time.monotonic()>until:
                    raise RuntimeError(f"missing {marker} in {log}\n{read()[-1200:]}")
                time.sleep(.1)
        try:
            wait("Done (")
            print((home/"build.txt").read_text(encoding="ascii").strip(),
                  "save-all flush","say WORKSHOP_READY",sep="\n",file=p.stdin,flush=True)
            wait("WORKSHOP_READY")
            print("stop",file=p.stdin,flush=True)
            require(p.wait(timeout=150)==0,"initial server failed")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait(timeout=30)
    raw=read()
    require("All dimensions are saved" in raw.partition("WORKSHOP_READY")[2] and
        not any(k in raw for k in ("Unknown or incomplete","Incorrect argument","Exception in thread",
            "Failed to save","Failed to set","not loaded","/ERROR]","<--[HERE]")),"check "+str(log))
    require((world/"level.dat").is_file() and (world/"region/r.0.0.mca").is_file(),"incomplete seed")
    (home/"prepared").write_text("Chronon live 1.21.1\n",encoding="ascii")


def inventory(world):
    paths=sorted(world.rglob("*"))
    require(not any(p.is_symlink() for p in paths),"link in world")
    return {p.relative_to(world).as_posix():digest(p) for p in paths if p.is_file()}


def seal(home):
    import shutil,uuid
    key=uuid.uuid4().hex
    folder=home/"checkpoints"/key
    world=home/"world"
    hashes=inventory(world)
    require("level.dat" in hashes and "region/r.0.0.mca" in hashes,"incomplete world")
    shutil.copytree(world,folder)
    require(inventory(folder)==hashes,"copy failed")
    meta=dict(token=key,install=digest(home/"install.json"),files=hashes)
    tmp=home/"next.json"
    tmp.write_text(json.dumps(meta,sort_keys=True)+"\n",encoding="utf8")
    os.replace(tmp,home/"sealed.json")


def checked(home,live):
    import re
    meta=json.loads((home/"sealed.json").read_text(encoding="utf8"))
    require(meta["install"]==digest(home/"install.json") and re.fullmatch("[0-9a-f]{32}",meta["token"]),"generation")
    world=home/"world" if live else home/"checkpoints"/meta["token"]
    require(world.is_dir() and not world.is_symlink() and inventory(world)==meta["files"],"mixed or changed generation")
    return world


def recover(home,target):
    import shutil
    lock=verify(home)
    source=checked(home,False)
    target=target.resolve()
    require(not target.exists() and not target.is_relative_to(home),"choose an unused independent directory")
    target.mkdir(parents=True)
    for name in [*lock["files"],"install.json","eula.txt","prepared"]:
        dst=target/name
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(home/name,dst)
    shutil.copytree(source,target/"world")
    require(inventory(target/"world")==inventory(source),"restore copy")
    verify(target)
    seal(target)
    return target


def run():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=25579)
    parser.add_argument("--prepare",action="store_true",help="build the initial workshop and stop")
    parser.add_argument("--status",action="store_true")
    parser.add_argument("--scan",action="store_true",help="check all input slots")
    parser.add_argument("--recover",type=Path,help="copy the last sealed stop to a new installation")
    args=parser.parse_args()
    with exclusive(HOME):
        lock=verify(HOME)
        marker=HOME/"session.open"
        if args.recover:
            print("Recovered",recover(HOME,args.recover))
            return
        require(not marker.exists(),"unclean shutdown, use --recover with an unused directory")
        if (HOME/"prepared").exists(): checked(HOME,True)
        if args.status:
            print("Chronon 8 / 1.21.1", "prepared" if (HOME/"prepared").exists() else "new")
            return
        require(1024<=args.port<=65535,"choose a port between 1024 and 65535")
        java=Path(os.environ.get("JDK21",lock["jdk"]))/"bin"/"java"
        if not (HOME/"prepared").exists():
            prepare(HOME,java)
            seal(HOME)
        if args.prepare:
            return
        properties(HOME,args.port)
        print(f"Chronon 8 | Minecraft 1.21.1 | 127.0.0.1:{args.port} | local offline profiles only",flush=True)
        print("Console: chronon  |  chronon panel  |  chronon pipes  |  chronon help  |  stop",flush=True)
        opts=["-Dchronon.scan=true"] if args.scan else []
        marker.write_text("Do not reopen a potentially split inventory and ledger.\n",encoding="ascii")
        p=subprocess.Popen([java,*opts,"@live.args"],cwd=HOME)
        try:
            rc=p.wait()
        except KeyboardInterrupt:
            rc=p.wait()
        log=(HOME/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        require(rc==0 and "All dimensions are saved" in log and "LIVE ready" in log and
                not any(x in log for x in ("/ERROR]", "Failed to save","Failed to store","Exception in thread",
                                            "Encountered an unexpected")),"unclean shutdown, check logs/latest.log")
        seal(HOME)
        marker.unlink()


if __name__=="__main__":
    run()
