"""Observe two unforced autosaves, isolate bad generations, then boot sealed worlds from span packs."""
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
import time

import bank184_runs as mapped
import cut195 as vault
import industrial188_runs as prior
import loader_buildable as build
from cut195 import cold,qa
from loader_buildable import lab,check

EXP=lab.ROOT/"experiments/195"
WATCH=EXP/"Observe.java"
LINE=12195000
KEY="data/command_storage_chronon.dat"


def sources():
    return build.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
        [WATCH,Path(__file__),*[Path(m.__file__) for m in (mapped,vault,cold,cold.v,qa,prior)]]}


def agent(work):
    cfg=dict(line.split("=",1) for line in mapped.names().decode("ascii").splitlines())
    text=build.base.MAPPINGS.read_text(encoding="utf8")
    section=text.split("\nnet.minecraft.nbt.NbtIo -> ")[1]
    sub=re.split(r"\n[^ #\n]",section,maxsplit=1)[0]
    key,=re.findall(r"void writeCompressed\(net.minecraft.nbt.CompoundTag,java.nio.file.Path\) -> (\w+)",sub)
    cfg.update(ledgerClass=section.split(":",1)[0],ledgerMethod=key,
               ledgerDesc="(L"+cfg["CompoundTag"]+";Ljava/nio/file/Path;)V")
    props="".join(f"{k}={v}\n" for k,v in cfg.items())
    classes=work/"classes"
    subprocess.run([lab.BIN/"javac","-proc:none","-encoding","UTF-8","--add-exports",
                    build.base.EXPORT,"-d",classes,WATCH],check=True)
    dest=work/"observer.jar"
    build.base.jar(dest,classes,{"META-INF/MANIFEST.MF":
        b"Manifest-Version: 1.0\r\nPremain-Class: chronon.cut.Observe\r\n\r\n",
        "cut195.properties":props.encode("ascii")})
    return dest


class Capture(prior.Live):
    def __enter__(self):
        self.fd=self.log.open("wb")
        env=dict(os.environ,JAVA_TOOL_OPTIONS="-Dchronon.trace=true -javaagent:observer.jar")
        self.proc=subprocess.Popen(prior.invoke(self.home,"--port",str(self.port),*self.options),cwd=self.home,
                stdin=subprocess.PIPE,stdout=self.fd,stderr=subprocess.STDOUT,text=True,encoding="ascii",env=env)
        try:
            self.wait("LIVE ready",timeout=100)
            self.wait("Done (")
        except BaseException:
            self.__exit__(True,None,None)
            raise
        return self


def lever(on):
    return "setblock 9 -59 7 minecraft:lever[face=floor,facing=north,powered="+str(on).lower()+"]"


def prepare(s):
    s.sync("setblock 8 -60 7 minecraft:barrel[facing=up]","setblock 9 -60 7 minecraft:gold_block",
           "setblock 10 -60 7 minecraft:barrel[facing=up]",
           "setblock 11 -60 7 minecraft:comparator[facing=west]",lever(True),
           "chronon bind 5 9 -60 7",f"chronon route 5 {LINE}",
           "item replace block 8 -60 7 container.0 with minecraft:cobbled_deepslate 1",
           "item replace block 8 -60 7 container.1 with minecraft:coal 1")
    s.wait(f"LIVE reply port=5 line={LINE} ",timeout=5)
    s.wait(f",5,{LINE},0,-1,-1,",timeout=6)
    s.sync(lever(False))
    s.wait(f",5,{LINE},1,0,3,",timeout=6)
    s.sync(lever(True))
    # The redstone gate blocks new input/output, not the completion of already accepted work.
    s.wait(f",5,{LINE},1,-1,-1,0,0,0,0,0,0,1,",timeout=6)


def release(s):
    s.wait(f",5,{LINE},1,-1,-1,0,0,0,0,0,0,1,",timeout=6)
    s.sync("chronon port 5",lever(False))
    s.wait(f",5,{LINE},1,2,0,",timeout=6)
    time.sleep(.45)
    s.sync(f"chronon route 5 {LINE+1}")
    s.wait(f",5,{LINE+1},0,0,0,",timeout=6)


def prove(s):
    s.wait(f",5,{LINE+1},0,0,0,",timeout=6)
    s.sync("chronon port 5",f"chronon route 5 {LINE}")
    s.wait(f",5,{LINE},0,0,0,",timeout=6)
    time.sleep(.9)
    prior.mark(s,"ONCE",'if data block 10 -60 7 Items[{id:"minecraft:deepslate_bricks",count:1}]')


def record(home,out,name,port,observer):
    shutil.copyfile(observer,home/"observer.jar")
    print("Starting",name,flush=True)
    opts=["--scan"] if name=="release" else []
    with Capture(home,port,name,*opts) as server:
        {"held":prepare,"release":release,"check":prove}[name](server)
        if name!="check":
            server.sync("chronon port 5","tick sprint 6500t")
            server.wait("Sprint completed",timeout=140)
            server.sync("chronon port 5")
            # No save-all and no barrier to force disk work. Read the live files before stop.
            time.sleep(1.25)
            build.legacy.shared.snapshot(home/"world",out,name+"-auto")
    text=server.read()
    check(sorted(re.findall(r"WATCH195 (\w+)",text))==["ledger","region","save"],"observer install")
    check("joined the game" not in text and "Failed to save" not in text,"unplanned activity")
    build.legacy.shared.snapshot(home/"world",out,name)
    clean=re.findall(r"(?:LIVE (?:module=|tickHook=|reply |move=|ready |signal=)|Sprint completed|"
                     r"\[Server\] VERIFIED_|All dimensions are saved)[^\r\n]*",text)
    for suffix,data in ((".txt","\n".join(clean).encode("ascii")+b"\n"),
                        (".csv",(home/"timing195.csv").read_bytes())):
        (out/(name+suffix+".gz")).write_bytes(gzip.compress(data,mtime=0))


def backup(home,store,stages,name):
    key=vault.backup(home,store)
    folder=store/lab.digest(home/"install.json")
    meta=cold.v.read(folder,key)
    refs=[r for row in meta["refs"].values() for r in row]
    check(meta["method"]=="span" and meta["prev"]==(stages[-1][0] if stages else None),"history")
    player={k:v for k,v in meta["files"].items() if k.startswith("playerdata/") and k.endswith(".dat")}
    check(not stages or stages[0][1]==player,"player changed while offline")
    stats=dict(stage=name,logical_B=sum(x[2] for x in refs),inherited_B=sum(n for who,_,n,_ in refs if who),
               manifest_B=(folder/key/"manifest").stat().st_size,pack_B=(folder/key/"pack").stat().st_size,
               players=len(player),files=len(meta["files"]))
    stages.append((key,player,stats))
    return key


def reject(home,store,folder,out):
    with vault.controller() as tool:
        original=cold.v.head(store/lab.digest(home/"install.json"))
        gates=[]
        def refused(label,reason):
            try:
                tool.backup(home,store)
            except ValueError as err:
                check(reason in str(err),"wrong refusal")
                gates.append(label)
            else:
                raise ValueError("mixed input sealed")
        # A legal pre-delivery ledger cannot be paired with the already delivered barrel.
        for live in (True,False):
            file=tool.rt.checked(home,live)/KEY
            raw=file.read_bytes()
            try:
                shutil.copyfile(out/"held.dat",file)
                refused("live" if live else "checkpoint","mixed or changed generation")
            finally:
                file.write_bytes(raw)
        marker=home/"session.open"
        check(not marker.exists(),"already open")
        try:
            marker.write_text("isolated unclean shutdown\n",encoding="ascii")
            refused("unclean","unclean shutdown")
        finally:
            marker.unlink()
        check(cold.v.head(store/lab.digest(home/"install.json"))==original,"head moved")
        # Remove the inherited pack without removing the complete world or full backup.
        root=store/lab.digest(home/"install.json")
        owners=sorted({who for row in cold.v.read(root,original)["refs"].values() for who,_,_,_ in row if who})
        check(owners,"no earlier pack")
        source=root/owners[0]/"pack"
        hidden=source.with_suffix(".hidden")
        target=folder/"refused"
        source.rename(hidden)
        try:
            try:
                tool.restore(home,store,target,original)
            except FileNotFoundError as err:
                check(owners[0] in str(err) and not target.exists(),"failed for unexpected reason")
                gates.append("missing")
            else:
                raise ValueError("silent fallback")
        finally:
            hidden.rename(source)
        return gates


def run(out,port,player):
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        work=Path(tmp)
        home,store=work/"factory",work/"store"
        observer=agent(work)
        if player:
            support=lab.WORK/"194-support"
            with vault.controller() as tool:
                lock=tool.verified(support)["files"]
                tool.rt.recover(support,home)
        else:
            lock=build.install(home)
            subprocess.run(prior.invoke(home,"--prepare"),check=True)
        stages=[]
        try:
            if player:
                build.legacy.shared.snapshot(home/"world",out,"seed")
            backup(home,store,stages,"seed")
            check(bool(stages[0][1])==player,"unexpected seed")
            for state in ("held","release","check"):
                record(home,out,state,port,observer)
                if state=="check":
                    break
                key=backup(home,store,stages,state)
                if state=="release":
                    gates=reject(home,store,work,out)
                target=vault.restore(home,store,work/state,key)
                with vault.controller() as tool:
                    check(tool.rt.inventory(target/"world")==tool.rt.inventory(home/"world"),"cross-generation restore")
                home=target
        except Exception:
            for p in work.glob("*/*.log"):
                if p.stem in ("held","release","check"):
                    print(p.stem,p.read_text(encoding="utf8",errors="replace")[-1750:])
            raise
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  os=platform.platform(),java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
                  bundle=lab.digest(build.base.BUNDLE),mappings=lab.digest(build.base.MAPPINGS),flags=lab.FLAGS,
                  observer=lab.digest(observer),server=lock,sources=sources(),port=port,refused=gates,
                  backups=[s[-1] for s in stages],files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25583)
    p.add_argument("--player-case",action="store_true",help="use only the dedicated sealed fixture from round 194")
    args=p.parse_args()
    run(args.output,args.port,args.player_case)
