"""Two real Java 1.21.1 Demo 11 clients on separate, never foregrounded Windows desktops."""
import argparse
from contextlib import ExitStack,contextmanager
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
from zipfile import ZipFile

import client11_installer as build
import client_smoke as prior
import loader_cooperative as host
from client_smoke import client,qa,factory,lab,check,screenshot,floating_splash
from line48_report import nbt,integer

ID="1.21.1-Chronon-Demo11"
LIB="dev/chronon/chronon-client/0.11.0/chronon-client-0.11.0.jar"
WEST,EAST="ChrononTest","ChrononTwo"
EXP=lab.ROOT/"experiments/229"


def install(root,jar,version,package):
    check(client.sha1(jar)==client.CLIENT and client.sha1(version)==qa.VERSION,"pinned game")
    base=root/"versions/1.21.1"
    base.mkdir(parents=True)
    shutil.copyfile(jar,base/"1.21.1.jar")
    shutil.copyfile(version,base/"1.21.1.json")
    library=root/"libraries"/LIB
    library.parent.mkdir(parents=True)
    target=root/"versions"/ID
    marker=root/"launcher_profiles.json"
    marker.write_bytes(b"leave launcher data intact")
    def cmd(artifact):
        return [lab.BIN/"java","-Dstderr.encoding=UTF-8","-Dstdout.encoding=UTF-8",
                "-Duser.home="+str(root.parent/"empty"),"-jar",artifact,"--install",root,"--offline"]
    subprocess.run(cmd(build.base.RELEASE),check=True)
    old=lab.manifest(root)
    def reject(reason):
        run=subprocess.run(cmd(package),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        check(run.returncode!=0 and reason.encode("utf8") in run.stderr,"expected refusal "+reason)
    library.write_bytes(b"conflict")
    reject("已有不同")
    check(not target.exists() and library.read_bytes()==b"conflict","library conflict")
    library.unlink()
    metadata=base/"1.21.1.json"
    metadata.write_bytes(b"!"+metadata.read_bytes()[1:])
    reject("未找到匹配")
    check(not target.exists() and not library.exists(),"changed profile")
    shutil.copyfile(version,metadata)
    subprocess.run(cmd(package),check=True)
    digests=lab.manifest(root)
    check(all(digests.get(k)==v for k,v in old.items()),"replaced Demo 10")
    reject("已有 "+ID)
    check(lab.manifest(root)==digests,"duplicate changed installation")
    profile=target/(ID+".json")
    spec=json.loads(profile.read_text(encoding="utf8"))
    expected=json.loads(version.read_text(encoding="utf8"))
    expected.update(id=ID,mainClass="dev.chronon.client.Bootstrap")
    args=expected["arguments"]["game"]
    args[args.index("--versionType")+1]="Chronon Demo 11"
    extra=spec["libraries"].pop(0)
    check(expected==spec and client.sha1(target/(ID+".jar"))==client.CLIENT,"profile")
    entry=extra["downloads"]["artifact"]
    check(entry["path"]==LIB and entry["sha1"]==client.sha1(library) and
          entry["size"]==library.stat().st_size and extra["name"]=="dev.chronon:chronon-client:0.11.0","library")
    with ZipFile(package) as archive:
        check(library.read_bytes()==archive.read("chronon-client.jar"),"bootstrap")
    return profile


def libraries(root,profile,mc):
    spec=json.loads(profile.read_text(encoding="utf8"))
    for lib in spec["libraries"][1:]:
        artifact=lib["downloads"]["artifact"]
        if any(rule.get("os",{}).get("name","windows")!="windows" for rule in lib.get("rules",[])): continue
        if "natives-windows-" in artifact["path"]: continue
        dest=root/"libraries"/artifact["path"]
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(mc/"libraries"/artifact["path"],dest)
    index=Path("assets/indexes/17.json")
    (root/index).parent.mkdir(parents=True)
    shutil.copyfile(mc/index,root/index)


def keys(c,*buttons):
    for key in buttons: c.key(ord(key) if isinstance(key,str) else key)


def expect(s,c,reply,*buttons):
    pos=len(s.read())
    keys(c,*buttons)
    s.wait("LIVE reply "+reply,start=pos,timeout=9)
    time.sleep(.45)
    print("Verified",reply,flush=True)


def confirm(s,c,reply,key):
    pos=len(s.read())
    keys(c,key)
    time.sleep(.24)
    check("LIVE reply " not in s.read()[pos:],"preview sent command")
    expect(s,c,reply,0x0d)


def diagnose(s,c,port,req,state,key="D"):
    pos=len(s.read())
    expect(s,c,f"inspect={port} req={req} ",key)
    row=next(x for x in s.read()[pos:].splitlines() if "LIVE reply inspect=" in x)
    print(row,flush=True)
    check(f"state={state} " in row and " loaded=1 sim=1 " in row,"machine state")


class Trial:
    def __init__(self,root,profile,args):
        self.root=root
        self.profile=profile
        self.args=args
        self.clients={}

    @contextmanager
    def session(self,s,label,who):
        folder=self.root.parent/label
        with patch.multiple(client,VERSION=client.sha1(self.profile),PLAYER=who):
            c=client.Client(folder,self.root,self.profile.with_suffix(".jar"),self.profile,s.port)
        c.cmd=c.cmd.replace(str(self.root/"assets"),str(self.args.minecraft/"assets"))
        c.cmd=c.cmd.replace("--version 1.21.1","--version "+ID)
        c.cmd=c.cmd.replace("--width 854 --height 480","--width 1280 --height 800")
        if who==EAST:
            c.cmd=c.cmd.replace("894d8a537f15495491d47615b33090ae","894d8a537f15495491d47615b33090af")
        c.cmd+=' --versionType "Chronon Demo 11"'
        check("dev.chronon.client.Bootstrap" in c.cmd and str(self.root/"libraries"/LIB) in c.cmd,"installed profile")
        with (folder/"options.txt").open("a",encoding="ascii") as f:
            f.write("lang:zh_cn\nguiScale:3\nchatScale:0.55\n")
        logfile=folder/"logs/latest.log"
        start=len(s.read())
        with c:
            try:
                yield c,start
            except Exception:
                if logfile.exists():
                    for line in logfile.read_text(encoding="utf8",errors="replace").splitlines():
                        if "Chronon workshop" in line or "[Chronon]" in line: print(line,flush=True)
                if not c.exited() and c.window(): screenshot(c,self.args.output/(label+"-failure.png"))
                raise
        s.wait(who+" left the game",start=start,timeout=30)
        log=logfile.read_text(encoding="utf8",errors="replace")
        replies=re.findall(r"\[Chronon\] ([^\r\n]*)",log)
        check("Chronon workshop unavailable" not in log and "Chronon display unavailable" not in log and
              "Chronon overlay disabled" not in log and "Chronon loading complete frames=" in log,"client startup")
        frames=int(log.split("Chronon loading complete frames=")[1].splitlines()[0])
        check(frames>=2 and replies and not any("recipe=pause" in x for x in replies),"workshop output")
        self.clients[label]=dict(c.info,who=who,loadingFrames=frames,replies=replies)

    def join(self,s,*players):
        pending={who:stack.enter_context(self.session(s,label,who)) for stack,who,label in players}
        handles={}
        overlay=set()
        until=time.monotonic()+180
        while True:
            joined=True
            tick=s.read()
            for who,(c,start) in pending.items():
                check(not c.exited(35) and time.monotonic()<until,"client startup "+who)
                hwnd=c.window()
                if hwnd and c.user.IsWindowVisible(hwnd):
                    check(handles.setdefault(who,hwnd.value)==hwnd.value and not floating_splash(c),"new game window")
                    logfile=c.folder/"logs/latest.log"
                    if logfile.exists():
                        log=logfile.read_text(encoding="utf8",errors="replace")
                        if "Chronon loading in game " in log and "Chronon loading complete frames=" not in log:
                            overlay.add(who)
                joined=joined and who+" joined the game" in tick[start:]
            if joined: break
        time.sleep(4)
        check(overlay==set(pending),"did not see overlay")
        for who,(c,_) in pending.items():
            check(c.window() and c.window().value==handles[who] and not floating_splash(c),"window after join")
            qa.mark(s,"SURVIVAL_"+who.upper(),f"if entity @a[name={who},gamemode=survival]")
        return {who:c for who,(c,_) in pending.items()}


def physical(s,c,who,x,z,block,label,extra=""):
    """Aim at an empty floor position and use the client's selected item exactly once."""
    qa.mark(s,label+"_AIR",f"if block {x} -60 {z} minecraft:air")
    s.sync(f"tp {who} {x}.5 -60 {z-2}.5 0 39")
    time.sleep(1)
    c.click()
    factory.poll(s,f"if block {x} -60 {z} minecraft:{block} "+extra,label)


def copper(s,c,dig):
    # The floor and its support are part of the original workshop. The camera ray
    # enters z=7 before y=-60, and still lies in z=7 on reaching the support.
    s.sync("tp ChrononTest 16.5 -60 6.5 0 68")
    time.sleep(1.1)
    if dig:
        hwnd=c.window()
        check(hwnd is not None and c.user.PostMessageW(hwnd,0x201,1,0),"mine start")
        try:
            for _ in range(35):
                if "[Server] VERIFIED_BROKEN" in s.sync("execute if block 16 -61 7 air run say VERIFIED_BROKEN"):
                    break
            else: raise ValueError("cable not mined")
        finally:
            check(c.user.PostMessageW(hwnd,0x202,0,0),"mine stop")
        time.sleep(.45)
        s.sync("tp ChrononTest 16.5 -61 7.5 180 35")
        factory.poll(s,"if items entity ChrononTest hotbar.3 minecraft:waxed_copper_block","SALVAGED")
    else:
        keys(c,"4")
        time.sleep(.35)
        c.click()
        factory.poll(s,"if block 16 -61 7 minecraft:waxed_copper_block "
                     "unless items entity ChrononTest hotbar.* minecraft:waxed_copper_block","REPAIRED")


def take(s,c,out):
    # Open the real GUI. A non-interactive desktop cannot reliably hover over a slot.
    # Take down the output barrel with a survival axe, pick up the contents and rebuild it.
    s.sync("tp ChrononTwo 24.5 -60 5.5 0 31")
    time.sleep(.95)
    c.click()
    time.sleep(1.1)
    screenshot(c,out/"take.png")
    keys(c,0x1b)
    time.sleep(.45)
    s.sync("give ChrononTwo minecraft:iron_axe")
    qa.mark(s,"AXE","if items entity ChrononTwo hotbar.0 minecraft:iron_axe")
    keys(c,"1")
    time.sleep(.5)
    hwnd=c.window()
    check(hwnd is not None and c.user.PostMessageW(hwnd,0x201,1,0),"barrel start")
    try:
        for _ in range(35):
            if "[Server] VERIFIED_DISMANTLED" in s.sync("execute if block 24 -60 7 air run say VERIFIED_DISMANTLED"):
                break
        else: raise ValueError("barrel not mined")
    finally:
        check(c.user.PostMessageW(hwnd,0x202,0,0),"barrel stop")
    time.sleep(.45)
    s.sync("tp ChrononTwo 24.5 -60 7.5 180 35")
    factory.poll(s,'if data entity ChrononTwo Inventory[{id:"minecraft:stone_bricks",count:2}] '
                 'if items entity ChrononTwo hotbar.* minecraft:barrel if block 24 -60 7 air',"TAKEN")
    select_item(s,c,"barrel")
    physical(s,c,EAST,24,7,"barrel","REBUILT","unless items entity ChrononTwo hotbar.* minecraft:barrel")
    select_item(s,c,"stone_bricks")


def select_item(s,c,item):
    # Pickups can arrive in either order. Only press a key for the verified hotbar slot.
    for i in (1,2):
        if "[Server] SLOT_OK" in s.sync(f"execute if items entity ChrononTwo hotbar.{i} minecraft:{item} run say SLOT_OK"):
            keys(c,str(i+1))
            time.sleep(.4)
            return
    raise ValueError("not found "+item)


def feed(s,c):
    # Server fixture supplies the initial raw stack. Each Q sends one real item to the hopper.
    s.sync("tp ChrononTest 6.5 -58 5.1 180 68")
    time.sleep(1)
    for key,kind,label in (("2","coal","FUEL"),("3","cobblestone","RAW")):
        keys(c,key)
        time.sleep(.3)
        keys(c,"Q","Q")
        factory.poll(s,'if data block 6 -60 4 Items[{id:"minecraft:'+kind+'",count:2}] '
                     f'unless items entity ChrononTest hotbar.* minecraft:{kind}',label)
    qa.mark(s,"VETO",'if data block 6 -60 4 Items[{id:"minecraft:coal",count:2}] '
            'if data block 6 -60 4 Items[{id:"minecraft:cobblestone",count:2}] '
            'unless items block 8 -60 4 container.* *')


def factory_visit(s,a,b,out):
    qa.mark(s,"TOGETHER","if entity @a[name=ChrononTest] if entity @a[name=ChrononTwo]")
    qa.mark(s,"TRUNK","if block 16 -61 7 minecraft:waxed_copper_block")
    # Power the south face, not the top. A redstone block on top would lock the adjacent hopper too.
    qa.mark(s,"LOCK_AIR","if block 7 -60 5 minecraft:air")
    s.sync("time set noon","tp ChrononTwo 24.5 -60 5.5 0 31",
           "setblock 7 -60 5 minecraft:redstone_block",
           "setblock 6 -59 4 minecraft:hopper[facing=down]",
           "setblock 6 -59 5 minecraft:polished_andesite",
           "give ChrononTest minecraft:iron_pickaxe",
           "give ChrononTest minecraft:coal 2","give ChrononTest minecraft:cobblestone 2")
    time.sleep(1)
    qa.mark(s,"KIT","if items entity ChrononTest hotbar.0 minecraft:iron_pickaxe "
            "if items entity ChrononTest hotbar.1 minecraft:coal "
            "if items entity ChrononTest hotbar.2 minecraft:cobblestone "
            "unless items entity ChrononTwo hotbar.* *")
    expect(s,a,"dispatch=0 off","K")
    diagnose(s,a,0,1,"POWER")
    time.sleep(10.5)
    screenshot(a,out/"locked.png")
    expect(s,a,"dispatch=0 off","D")
    pos=len(s.read())
    keys(a,"4",0x1b)
    check("LIVE reply " not in s.read()[pos:],"cancelled recipe escaped preview")
    confirm(s,a,"grid=0 recipe=stone","2")
    keys(a,*([0x09]*7),"1",0x0d)
    confirm(s,a,"dispatch=0 split 0 4 7 1 a=0,0,0 b=0,0,0 next=-1","J")
    keys(a,"K")
    time.sleep(.45)
    print("Mining boundary copper",flush=True)
    copper(s,a,True)
    feed(s,a)
    s.sync("setblock 7 -60 5 minecraft:air")
    time.sleep(5.2)
    expect(s,b,"dispatch=0 split 0 4 7 1 a=1,0,1 b=0,0,0 next=-1","K")
    expect(s,b,"bank=4 slot=7 stone,slate,cap=0,0,0","I")
    qa.mark(s,"CUT","if block 16 -61 7 minecraft:air unless items block 24 -60 7 container.* *")
    diagnose(s,b,0,1,"OPEN")
    expect(s,b,"dispatch=0 split 0 4 7 1 a=1,0,1 b=0,0,0 next=-1","D")
    print("Reusing the salvaged block",flush=True)
    copper(s,a,False)
    time.sleep(1.5)
    expect(s,b,"dispatch=0 split 0 4 7 1 a=1,0,1 b=1,0,1 next=-1","R")
    expect(s,b,"bank=4 slot=7 stone,slate,cap=1,0,1","I")
    time.sleep(10.5)
    screenshot(b,out/"stock.png")
    keys(b,0x09,"4")
    expect(s,b,"dispatch=4 off",0x0d)
    keys(b,"F")
    confirm(s,b,"dispatch=4 collect 0 4 7 stone a=1,0,1 b=1,0,1 next=0","H")
    factory.poll(s,'if data block 24 -60 7 Items[{Slot:0b,id:"minecraft:stone_bricks",count:2}]',"ARRIVED")
    diagnose(s,b,4,2,"OPEN")
    diagnose(s,b,4,3,"OPEN","R")
    time.sleep(10.5)
    screenshot(b,out/"east.png")
    expect(s,b,"dispatch=4 collect 0 4 7 stone a=0,0,0 b=0,0,0 next=-1","D")
    keys(b,"K")
    time.sleep(.5)
    print("East player opens output barrel and places a product",flush=True)
    take(s,b,out)
    physical(s,b,EAST,27,5,"stone_bricks","PLACED",
             'if data entity ChrononTwo Inventory[{id:"minecraft:stone_bricks",count:1}]')
    expect(s,a,"dispatch=0 split 0 4 7 1 a=0,0,0 b=0,0,0 next=0","K")
    diagnose(s,a,0,2,"OPEN")
    keys(a,"K")
    time.sleep(.35)


def check_goods(s,tag):
    qa.mark(s,tag,'if data entity ChrononTwo Inventory[{id:"minecraft:stone_bricks",count:1}] '
            'unless items block 24 -60 7 container.* * if block 27 -60 5 minecraft:stone_bricks '
            'if block 16 -61 7 minecraft:waxed_copper_block')


def return_visit(s,b,out):
    check_goods(s,"COLD")
    expect(s,b,"dispatch=0 split 0 4 7 1 a=0,0,0 b=0,0,0 next=0","K")
    keys(b,0x09,"4")
    expect(s,b,"dispatch=4 collect 0 4 7 stone a=0,0,0 b=0,0,0 next=-1",0x0d)
    diagnose(s,b,4,1,"OPEN")
    keys(b,"K")
    time.sleep(.35)
    select_item(s,b,"stone_bricks")
    physical(s,b,EAST,28,5,"stone_bricks","SECOND",
             "unless items entity ChrononTwo inventory.* minecraft:stone_bricks "
             "unless items entity ChrononTwo hotbar.* minecraft:stone_bricks "
             "unless items block 24 -60 7 container.* *")
    s.sync("tp ChrononTwo 27.5 -60 2.5 0 23","time set noon")
    time.sleep(10.5)
    screenshot(b,out/"placed.png")


def inventory_cut(tag):
    # Only re-encode the inventory fields, never publish synthetic player IDs or other session data.
    def number(n,width=4):
        return int(n).to_bytes(width,"big")
    def blob(k,item):
        if k==8: return number(len(item),2)+item
        if k==9:
            kind,items=item
            return bytes([kind])+number(len(items))+b"".join(blob(kind,v) for v in items)
        if k==10:
            return b"".join(bytes([kind])+blob(8,name)+blob(kind,val)
                            for name,(kind,val) in item.items())+bytes([0])
        if k in (7,11,12): return number(len(item)//{7:1,11:4,12:8}[k])+item
        return item
    fields={k:tag[k] for k in (b"Inventory",b"EnderItems",b"playerGameType")}
    encoded=b"\x0a\x00\x00"+blob(10,fields)
    check(nbt.compound(encoded)==fields,"player cut")
    return encoded


def save(s,out,tag):
    world=s.home/"world"
    qa.qa.runtime(s.home).checked(s.home,True)
    region=nbt.region((world/"region/r.0.0.mca").read_bytes())
    for chunk in (0,1): (out/f"{tag}-{chunk}.bin").write_bytes(region[chunk])
    shutil.copyfile(world/"data/command_storage_chronon.dat",out/(tag+".dat"))
    labels=[]
    for file in (world/"playerdata").glob("*.dat"):
        data=nbt.compound(gzip.decompress(file.read_bytes()))
        pick=any(v[b"id"][1]==b"minecraft:iron_pickaxe" for v in data[b"Inventory"][1][1])
        role="west" if pick else "east"
        check(role not in labels,"player identity")
        labels.append(role)
        (out/(tag+"-"+role+".nbt")).write_bytes(inventory_cut(data))
    check(set(labels)=={"west","east"},"both players saved")
    rows=re.findall(r"(?:LIVE (?:module=|tickHook=|activity=|reply |burn=|motor=|power=|move=|depot=|ready |dispatch=|pipes=|signal=)|"
                    r"\[Server\] VERIFIED_|Chronon(?:Test|Two) (?:joined|left) the game|"
                    r"All dimensions are saved)[^\r\n]*",s.read())
    (out/(tag+".txt")).write_text("\n".join(rows)+"\n",encoding="ascii",newline="\n")


def play(t,home,out):
    with qa.Live(home,t.args.port,"visit") as s:
        with ExitStack() as west:
            with ExitStack() as east:
                pair=t.join(s,(west,WEST,"west"),(east,EAST,"east"))
                factory_visit(s,pair[WEST],pair[EAST],out)
            with ExitStack() as back:
                b=t.join(s,(back,EAST,"reconnect"))[EAST]
                check_goods(s,"RECONNECTED")
                expect(s,b,"dispatch=0 split 0 4 7 1 a=0,0,0 b=0,0,0 next=0","K")
                diagnose(s,b,0,1,"OPEN")
                keys(b,"K")
        s.sync("chronon","save-all flush")
    save(s,out,"visit")
    print("Reconnected before orderly stop",flush=True)
    with qa.Live(home,t.args.port,"cold") as s:
        with ExitStack() as back:
            b=t.join(s,(back,EAST,"cold"))[EAST]
            return_visit(s,b,out)
        s.sync("chronon","save-all flush")
    save(s,out,"cold")
    print("Reloaded and built from the retained player inventory",flush=True)


def run(args):
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as work:
        root=Path(work)/"协作 QA"/".minecraft"
        profile=install(root,args.client,args.version,args.installer.resolve())
        if args.install_only: return
        libraries(root,profile,args.minecraft)
        home=Path(work)/"world11"
        server=host.install(home)
        subprocess.run(qa.invoke(home,"--prepare"),check=True)
        t=Trial(root,profile,args)
        with patch.object(qa,"ORDER",factory.ORDER):
            play(t,home,out)
        java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
        record=dict(profile=ID,port=args.port,installer=lab.digest(args.installer),
                    game=client.CLIENT,vanillaJson=qa.VERSION,java=java.splitlines(),os=platform.system(),
                    platform=platform.version(),python=platform.python_version(),
                    entry=lab.digest(root/"libraries"/LIB),server=server,clients=t.clients,
                    sources=sources(),files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(record,indent=2)+"\n",encoding="ascii",newline="\n")


def sources():
    paths=[Path(__file__),Path(prior.__file__),Path(build.__file__),Path(build.base.__file__),
           Path(client.__file__),Path(factory.__file__),Path(qa.__file__),Path(qa.qa.__file__),
           Path(nbt.__file__),Path(__file__).with_name("industrial188_runs.py"),
           Path(__file__).with_name("client11_tests.py"),build.RELEASE.parent/"Install Chronon Demo11.cmd"]
    for path in (build.SRC.parent,build.base.SRC.parent): paths.extend(path.rglob("*.java"))
    return host.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in sorted(paths)}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("minecraft","client","version"): p.add_argument(name,type=Path)
    p.add_argument("--installer",type=Path,default=build.RELEASE)
    p.add_argument("--port",type=int,default=25729)
    p.add_argument("--output",type=Path,required=True,help="fresh archive directory")
    p.add_argument("--install-only",action="store_true")
    run(p.parse_args())
