"""Take validated in-tick epoch backups on a disposable real Demo 6 installation only."""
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

import cut195_runs as old
import loader_direct as direct
from cut195_runs import prior as p, vault, lab, check
from cut195_report import native, inventory, chunk, integer, nbt

v=vault.cold.v
WATCH=lab.ROOT/"experiments/203/Epoch.java"
STAGES=("raw","held","barrel","natural","player","cold")


def sources():
    return direct.sources()|old.sources()|p.sources()|{f.relative_to(lab.ROOT).as_posix():lab.digest(f) for f in
        (Path(__file__),WATCH,lab.ROOT/"tools/cut195_report.py")}


def compile_agent(work):
    classes=work/"classes"
    subprocess.run([lab.BIN/"javac","-proc:none","-encoding","UTF-8","--add-exports",
                    old.build.base.EXPORT,"-d",classes,WATCH],check=True)
    dest=work/"observer.jar"
    old.build.base.jar(dest,classes,{"META-INF/MANIFEST.MF":
        b"Manifest-Version: 1.0\r\nPremain-Class: chronon.epoch.Epoch\r\n\r\n",
        "epoch203.properties":old.mapped.names()})
    return dest


def item(inv,kind):
    check(inv in ({},{0:("minecraft:"+kind,1)}),"unexpected inventory "+str(inv))
    return len(inv)


def player(world):
    f,=(world/"playerdata").glob("*.dat")
    tag=nbt.compound(gzip.decompress(f.read_bytes()))
    check(not tag[b"EnderItems"][1][1],"ender items")
    inv=inventory({b"Items":tag[b"Inventory"]})
    if not inv: return [0,0]
    if inv=={0:("minecraft:cobblestone",1)}: return [1,0]
    return [0,item(inv,"stone_bricks")]


def validate(out,label,carried):
    totals,docks,records=native(out/(label+".dat"))
    body=chunk(out/(label+".bin"))
    coal=item(inventory(body[6,-60,2]),"coal")
    brick=item(inventory(body[8,-60,2]),"stone_bricks")
    signal=integer(body[9,-60,2],b"OutputSignal")
    check(not inventory(body[6,-60,4]) and not inventory(body[8,-60,4]),"other port")
    if label!="natural":
        check(docks==((0,7,-60,4,203),(1,7,-60,10,1),(2,7,-60,2,203),(3,7,-60,12,3)),"directory "+str(docks))
        transport=[(6,-59,4),(7,-61,7)]
        if label in ("player","cold"):
            transport.extend(((8,-61,2),(8,-61,3),(7,-61,3)))
        check(all(not inventory(body[k]) for k in transport),"unexpected in-flight item")
        c=int(label!="raw")
        b=int(label not in ("raw","held"))
        check((totals,records)==((c,0,c,b,0),((203,0,0,0,0,0,1,0),) if c-b else ()),"ledger")
        check((coal,brick,signal)==(1-c,int(label=="barrel"),int(label=="barrel")),"inventory/signal")
        check(carried==[int(label=="raw"),int(label=="player")],"carried "+str(carried))
    return dict(stage=label,coal=coal,barrel=brick,signal=signal,accepted=totals[0],
                delivered=totals[3],pending=sum(r[-2] for r in records),raw=carried[0],product=carried[1])


def project(world,out,label):
    old.build.legacy.shared.snapshot(world,out,label)
    inventory=player(world)
    print(label,inventory,flush=True)
    row=validate(out,label,inventory)
    print(row,flush=True)
    return inventory


def index(world):
    files={}
    dirs=[]
    def visit(d):
        for f in sorted(v.plain(d,True).iterdir()):
            name=v.safe(f.relative_to(world).as_posix())
            if f.is_dir():
                dirs.append(name)
                visit(f)
            elif name!="session.lock":
                files[name]=lab.digest(v.plain(f))
    visit(world)
    return files,dirs


class Backup:
    def __init__(self,home,out):
        self.home=home
        self.out=out
        self.root=home/"epoch203"
        self.root.mkdir()
        self.store=home.parent/"store"
        self.store.mkdir()
        self.folder=self.store/lab.digest(home/"install.json")
        self.keys={}
        self.players={}
        self.stats=[]

    def gate(self,s,stage):
        f=self.root/stage
        forced=stage!="natural"
        if forced: f.with_suffix(".ask").touch()
        limit=time.monotonic()+(40 if forced else 420)
        while not f.with_suffix(".ready").is_file():
            if s.proc.poll() is not None or time.monotonic()>limit:
                raise RuntimeError("missing "+stage+"\n"+s.read()[-1300:])
            time.sleep(.002 if forced else .01)
        try:
            source=self.home/"world"
            if forced:
                before=index(source)
                shutil.copytree(source,f,ignore=lambda d,_:["session.lock"] if Path(d)==source else [])
                check(before==v.inspect(f)==index(source),"unstable source")
            self.players[stage]=project(f if forced else source,self.out,stage)
            if forced:
                key=v.snapshot(f,self.folder,"span",before[0])
                parent=self.keys[next(reversed(self.keys))] if self.keys else None
                self.keys[stage]=key
                meta=v.read(self.folder,key)
                check(meta["prev"]==parent and meta["dirs"]==before[1],"unexpected history")
                refs=[r for row in meta["refs"].values() for r in row]
                self.stats.append(dict(stage=stage,logical_B=sum(x[2] for x in refs),
                    inherited_B=sum(n for who,_,n,_ in refs if who),files=len(before[0]),
                    manifest_B=(self.folder/key/"manifest").stat().st_size,
                    pack_B=(self.folder/key/"pack").stat().st_size))
        except BaseException:
            f.with_suffix(".fail").touch()
            raise
        f.with_suffix(".ok").touch()

    def restore(self):
        key=self.keys["player"]
        base=self.home.parent
        target=base/"cold"
        stale=self.root/"player"
        expected=v.inspect(stale)
        f,=(stale/"playerdata").glob("*.dat")
        shutil.copyfile(self.root/"raw"/"playerdata"/f.name,f)
        try: v.snapshot(stale,self.folder,"span",expected[0])
        except ValueError as e: check(str(e)=="mixed source generation","stale rejection")
        else: raise AssertionError("accepted stale player")
        check(v.head(self.folder)==key,"changed head")
        refs=v.read(self.folder,key)["refs"]
        who=next(w for seq in refs.values() for w,*_ in seq if w)
        pack=self.folder/who/"pack"
        pack.rename(pack.with_suffix(".lost"))
        try:
            try: vault.restore(self.home,self.store,target,key)
            except FileNotFoundError as err:
                check(who in str(err) and not target.exists(),"partial restore")
            else: raise AssertionError("accepted lost payload")
        finally: pack.with_suffix(".lost").rename(pack)
        vault.restore(self.home,self.store,target,key)
        check(v.inspect(target/"world")==expected,"restored generation")
        return target


def archive(s,out,label):
    text=s.read()
    clean=re.findall(r"(?:LIVE (?:module=|tickHook=|reply |move=|ready |signal=)|ChrononTest (?:joined|left) the game|"
                     r"\[Server\] VERIFIED_|All dimensions are saved|EPOCH203 \w+|Sprint completed)[^\r\n]*",text)
    (out/(label+".txt.gz")).write_bytes(gzip.compress(("\n".join(clean)+"\n").encode("ascii"),mtime=0))
    log=(s.home/"player/logs/latest.log").read_text(encoding="utf8",errors="replace")
    lifecycle=re.findall(r"(?:Setting user: ChrononTest|Connecting to 127\.0\.0\.1, \d+|"
                         r"\[Chronon\] port=0 [^\r\n]+|Stopping!)",log)
    (out/(label+"-client.txt")).write_text("\n".join(lifecycle)+"\n",encoding="ascii",newline="\n")
    if label=="play":
        data=(s.home/"epoch203/ticks.csv").read_bytes()
        (out/"ticks.csv.gz").write_bytes(gzip.compress(data,mtime=0))


def play(backup,client,port,sprint):
    home=backup.home
    with old.Capture(home,port,"play") as s:
        s.wait("EPOCH203 edge",timeout=3)
        s.wait("EPOCH203 save",timeout=3)
        with p.client.Client(home/"player",*client,port) as c:
            s.wait("ChrononTest joined the game",timeout=160)
            time.sleep(4)
            p.command(c,"/chronon route 0 203")
            s.wait("LIVE reply port=0 line=203",timeout=10)
            s.sync("chronon route 2 203",p.lever(2,True),
                   "item replace block 6 -60 2 container.0 with minecraft:coal 1",
                   "setblock 6 -59 4 minecraft:hopper[facing=down]",
                   'setblock 7 -61 7 minecraft:dropper[facing=up]{Items:[{Slot:0b,id:"minecraft:cobblestone",count:1}]}',
                   "tp ChrononTest 7.5 -60 7.5 180 68","setblock 7 -61 8 minecraft:redstone_block")
            time.sleep(1.6)
            p.mark(s,"RAW","if items entity ChrononTest hotbar.0 minecraft:cobblestone")
            backup.gate(s,"raw")
            s.sync("setblock 6 -59 5 minecraft:polished_andesite","tp ChrononTest 6.5 -58 5.1 180 68")
            time.sleep(.68)
            c.key(0x51)
            s.wait(",0,203,0,0,1,0,1,0,0,0,0,0,",timeout=6)
            s.sync(p.lever(4,True),p.lever(2,False))
            s.wait(",2,203,1,0,3,1,1,0,0,0,0,0,",timeout=6)
            s.sync(p.lever(2,True))
            s.wait(",0,203,1,-1,-1,0,0,0,0,0,1,0,",timeout=6)
            p.mark(s,"PAID","unless items entity ChrononTest hotbar.* * unless items block 6 -60 4 container.* *")
            backup.gate(s,"held")
            time.sleep(11)
            s.sync(p.lever(2,False))
            s.wait(",2,203,1,1,0,0,0,0,0,0,0,0,",timeout=6)
            time.sleep(.6)
            backup.gate(s,"barrel")
            s.sync("setblock 8 -61 2 minecraft:hopper[facing=south]","setblock 8 -61 3 minecraft:hopper[facing=west]",
                   "setblock 7 -61 3 minecraft:dropper[facing=up]")
            time.sleep(1.5)
            p.mark(s,"ROUTED",'if data block 7 -61 3 Items[{id:"minecraft:stone_bricks",count:1}]')
            s.sync("tp ChrononTest 7.5 -60 3.5 180 68","setblock 7 -61 4 minecraft:redstone_block")
            time.sleep(1.6)
            p.mark(s,"PRODUCT","if items entity ChrononTest hotbar.0 minecraft:stone_bricks")
            if sprint: s.send("tick sprint 6500t")
            backup.gate(s,"natural")
            if sprint: s.wait("Sprint completed",timeout=140)
            backup.gate(s,"player")
            s.sync("chronon route 2 3")
            s.wait("LIVE reply port=2 line=3")
        s.wait("ChrononTest left the game")
    archive(s,backup.out,"play")
    return c.info


def cold(backup,client,port):
    home=backup.restore()
    with p.Live(home,port,"cold","--scan") as s:
        with p.client.Client(home/"player",*client,port) as c:
            s.wait("ChrononTest joined the game",timeout=160)
            time.sleep(4)
            p.mark(s,"REJOIN","if items entity ChrononTest hotbar.0 minecraft:stone_bricks unless items block 8 -60 2 container.* *")
            s.sync("chronon port 2","tp ChrononTest 3.5 -60 3.5 0 39")
            time.sleep(1.1)
            c.click()
            time.sleep(.8)
            p.mark(s,"PLACED","if block 3 -60 5 minecraft:stone_bricks unless items entity ChrononTest hotbar.* *")
        s.wait("ChrononTest left the game")
    archive(s,backup.out,"cold")
    backup.players["cold"]=project(home/"world",backup.out,"cold")


def collect(work,args):
    seed=work/"seed"
    lock=direct.install(seed)
    subprocess.run(p.invoke(seed,"--prepare"),check=True)
    observer=compile_agent(work)
    client=(args.mc,args.jar,args.version)
    for mode in args.modes:
        print("Starting",mode,flush=True)
        base=work/mode
        base.mkdir()
        home=base/"home"
        shutil.copytree(seed,home)
        shutil.copyfile(observer,home/"observer.jar")
        out=args.root/mode
        out.mkdir(parents=True)
        backup=Backup(home,out)
        with patch.object(p.client,"VERSION",p.VERSION):
            info=play(backup,client,args.port,mode=="sprint")
            cold(backup,client,args.port)
        meta=dict(sources=sources(),client=info,mode=mode,platform=platform.platform(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
                  bundle=lab.digest(old.build.base.BUNDLE),mappings=lab.digest(old.build.base.MAPPINGS),
                  flags=lab.FLAGS,observer=lab.digest(observer),port=args.port,files=lab.manifest(out),
                  install=lock,stats=backup.stats,players=backup.players,seed=lab.digest(seed/"sealed.json"),
                  faults=["stale_player","missing_pack"],verified_restore=True)
        (out/"meta.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("root","mc","jar","version"): parser.add_argument(arg,type=Path)
    parser.add_argument("--port",type=int,default=25583)
    parser.add_argument("--modes",nargs="+",choices=("normal","sprint"),default=["normal","sprint"])
    a=parser.parse_args()
    with tempfile.TemporaryDirectory(dir=lab.WORK,prefix="epoch203-",delete=False) as tmp:
        work=Path(tmp)
        try:
            collect(work,a)
        except BaseException:
            print("Failed disposable fixture retained:",work.name)
            for log in work.glob("*/*/*.log"):
                if log.stem in ("play","cold"):
                    print(log.stem,log.read_text(encoding="utf8",errors="replace")[-1050:])
            raise
        check(work.resolve().parent==lab.WORK.resolve() and work.name.startswith("epoch203-"),"foreign directory")
        shutil.rmtree(work)
