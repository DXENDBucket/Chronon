"""Two isolated survival clients. No player world, account or launcher is modified."""
import argparse
from contextlib import ExitStack,contextmanager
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
from unittest.mock import patch
from zipfile import ZipFile

import client11_play as d
from client11_play import WEST,EAST,lab,check,client,qa,keys,screenshot,nbt
from factory222_runs import poll,mark
import client12_installer as build
import loader_remote as host

ID="1.21.1-Chronon-Demo12"
LIB="dev/chronon/chronon-client/0.12.0/chronon-client-0.12.0.jar"
EXP=lab.ROOT/"experiments/238"
SLOT=99_999_999
SPLIT="dispatch=0 split 0 4 99999999 1"
COLLECT="collect 0 4 99999999 stone"
LOCK="setblock 7 -60 5 minecraft:redstone_block"
GATE="setblock 535 -60 6 minecraft:redstone_block"
PROBE=EXP/"Witness238.java"


def witness(root):
    with tempfile.TemporaryDirectory(dir=root) as work:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",host.base.EXPORT,
                        "-d",work,PROBE],check=True)
        host.base.jar(root/"witness.jar",Path(work),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.probe.Witness238\r\n\r\n"})


def install(root,jar,version,package):
    d.install(root,jar,version,build.legacy.RELEASE)
    before=lab.manifest(root)
    library=root/"libraries"/LIB
    target=root/"versions"/ID
    library.parent.mkdir(parents=True)
    def invoke():
        return [lab.BIN/"java","-Dstderr.encoding=UTF-8","-Dstdout.encoding=UTF-8",
                "-Duser.home="+str(root.parent/"empty"),"-jar",package,"--install",root,"--offline"]
    def reject(why):
        r=subprocess.run(invoke(),stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        check(r.returncode!=0 and why.encode() in r.stderr,"expected "+why)
    library.write_bytes(b"foreign")
    reject("已有不同")
    check(not target.exists() and library.read_bytes()==b"foreign","library collision")
    library.unlink()
    metadata=root/"versions/1.21.1/1.21.1.json"
    metadata.write_bytes(b"!"+metadata.read_bytes()[1:])
    reject("未找到匹配")
    check(not target.exists() and not library.exists(),"corrupt profile")
    shutil.copyfile(version,metadata)
    subprocess.run(invoke(),check=True)
    after=lab.manifest(root)
    check(all(after.get(k)==v for k,v in before.items()),"changed Demo 10/11")
    reject("已有 "+ID)
    check(lab.manifest(root)==after,"duplicate")
    profile=target/(ID+".json")
    spec=json.loads(profile.read_text(encoding="utf8"))
    expected=json.loads(version.read_text(encoding="utf8"))
    expected.update(id=ID,mainClass="dev.chronon.client.Bootstrap")
    args=expected["arguments"]["game"]
    args[args.index("--versionType")+1]="Chronon Demo 12"
    extra=spec["libraries"].pop(0)
    check(expected==spec and client.sha1(target/(ID+".jar"))==client.CLIENT,"profile")
    entry=extra["downloads"]["artifact"]
    check(entry["path"]==LIB and entry["sha1"]==client.sha1(library) and
          entry["size"]==library.stat().st_size and extra["name"]=="dev.chronon:chronon-client:0.12.0","library")
    with ZipFile(package) as archive: check(library.read_bytes()==archive.read("chronon-client.jar"),"bootstrap")
    return profile


def source(c):
    return (c.folder/"logs/latest.log").read_text(encoding="utf8",errors="replace")


def latencies(c):
    return [list(map(int,t)) for t in re.findall(r"Chronon latency=(\d+),(\d+),(\d+),(\d+)",source(c))]


class TimedClient(client.Client):
    planned=0

    def prepare(self,n):
        # Plan the next user input before pressing any command key. No reissue on a missing reply.
        delay=self.planned-time.monotonic()-(7-n)*1.25
        if delay>0: time.sleep(delay)
        self.planned=max(self.planned,time.monotonic())+n*1.25

    def __enter__(self):
        self.cmd=self.cmd.replace("--versionType \"Chronon Demo 11\"","--versionType \"Chronon Demo 12\"")
        self.cmd=self.cmd.replace("-Xmx2G","-Xmx2G -Dchronon.timeline=true "
             "-Dsun.net.client.defaultReadTimeout=8000 -Dsun.net.client.defaultConnectTimeout=8000")
        check("Chronon Demo 12" in self.cmd and "chronon.timeline=true" in self.cmd,"client arguments")
        return super().__enter__()


class TimedServer(qa.Live):
    """Bracket harness interventions with current-world ticks, retaining both readings on a boundary."""
    def __enter__(self):
        with patch.dict(os.environ,JDK_JAVA_OPTIONS="-javaagent:../witness.jar"):
            return super().__enter__()

    def sync(self,*commands):
        return super().sync("time query gametime",*commands,"time query gametime")


class Trial(d.Trial):
    @contextmanager
    def session(self,s,label,who):
        with super().session(s,label,who) as (c,start):
            yield c,start
        self.clients[label]["latencies"]=latencies(c)


def close(c):
    keys(c,"K")
    time.sleep(.37)


def expect(s,c,reply,*buttons):
    c.prepare(3)
    d.expect(s,c,reply,*buttons)


def confirm(s,c,reply,key):
    c.prepare(1)
    d.confirm(s,c,reply,key)


def select_port(s,c,p):
    keys(c,0x09,str(p))
    expect(s,c,f"dispatch={p} ",0x0d)


def notice(s,label):
    s.sync("say VERIFIED_"+label)
    print("Stage",label,flush=True)


def observe(s,c,p,key="R",quiet=False):
    """Log time to an actual accepted response. Never use a server print as delivery proof."""
    c.prepare(1)
    before=len(s.read())
    n=len(latencies(c))
    start=time.monotonic()
    if key=="select":
        keys(c,0x09,str(p),0x0d)
    else: keys(c,key)
    while True:
        timing=latencies(c)
        if len(timing)>n: break
        if time.monotonic()-start>8:
            tail=re.findall(r"LIVE reply [^\r\n]*",s.read()[before:])
            raise RuntimeError(f"{p} no response {tail}")
        time.sleep(.04)
    port,req,rev,_=timing[-1]
    check(port==p and len(timing)==n+1,"diagnostic response")
    lines=re.findall(r"LIVE reply (observe=[^\r\n]+)",s.read()[before:])
    check(len(lines)==1 and lines[0].startswith(f"observe={p} req={req} rev={rev} "),"matching diagnostic")
    if not quiet: print(lines[0],flush=True)
    return dict(part.split("=") for part in lines[0].split())


def await_view(s,c,p,**fields):
    until=time.monotonic()+25
    while True:
        response=observe(s,c,p,quiet=True)
        if all(response[k]==str(value) for k,value in fields.items()): return response
        if time.monotonic()>=until: raise RuntimeError(f"wanted {fields}, saw {response}")
        time.sleep(.34)


def moved(s,p,state,start):
    until=time.monotonic()+45
    while time.monotonic()<until:
        if re.search(rf"LIVE move=\d+,{p},{p},[^,\r\n]+,[^\r\n]*,{state}\b",s.read()[start:]): return
        time.sleep(.08)
    raise RuntimeError(f"missing {p} {state}")


def unloaded(s,start,*chunks):
    """No Level reads or probe commands. Wait for actual ServerLevel.unload returns."""
    until=time.monotonic()+45
    while time.monotonic()<until:
        done=set(map(int,re.findall(r"LIVE site=\d+,(\d+),unload,-",s.read()[start:])))
        if set(chunks)<=done: return
        time.sleep(.15)
    raise RuntimeError(f"no unload {chunks} only {done}")


def position(s,who,x,z,tag,dim="overworld",y=-60):
    mark(s,tag+"_REQUEST",f"if entity @a[name={who}]")
    pos=len(s.read())
    s.sync(f"execute in minecraft:{dim} run tp {who} {x}.5 {y} {z}.5 0 32")
    poll(s,f"in minecraft:{dim} positioned {x}.5 {y} {z}.5 if entity @a[name={who},distance=..1.5]",tag+"_ACCEPT")
    return pos


def block_break(s,c,who,x,y,z,label):
    hwnd=c.window()
    check(hwnd is not None and c.user.PostMessageW(hwnd,0x201,1,0),"start mining")
    try:
        for _ in range(35):
            if "[Server] VERIFIED_"+label in s.sync(f"execute if block {x} {y} {z} air run say VERIFIED_"+label):
                break
        else: raise ValueError(label+" missing")
    finally:
        check(c.user.PostMessageW(hwnd,0x202,0,0),"stop mining")
    time.sleep(.45)
    s.sync(f"tp {who} {x}.5 {y} {z}.5 180 35")


def select_item(s,c,who,item):
    for slot in range(9):
        if "[Server] SLOT_OK" in s.sync(f"execute if items entity {who} hotbar.{slot} minecraft:{item} run say SLOT_OK"):
            keys(c,str(slot+1))
            time.sleep(.38)
            return
    raise ValueError("missing "+item)


def relocate_cable(s,c):
    s.sync("tp ChrononTwo 528.5 -60 6.5 0 68")
    keys(c,"1")
    time.sleep(1)
    block_break(s,c,EAST,528,-61,7,"CUT")
    poll(s,"if items entity ChrononTwo hotbar.2 minecraft:waxed_copper_block","COPPER")
    expect(s,c,SPLIT,"K")
    select_port(s,c,6)
    observe(s,c,6,"D")
    await_view(s,c,6,state="CUT",now="LIVE")
    close(c)
    s.sync("tp ChrononTwo 528.5 -60 6.5 0 68")
    keys(c,"3")
    time.sleep(1)
    c.click()
    poll(s,"if block 528 -61 7 minecraft:waxed_copper_block "
         "unless items entity ChrononTwo hotbar.* minecraft:waxed_copper_block","WIRED")
    moved(s,6,"OPEN",len(s.read()))


def take(s,c,who,x,qty,tag,out):
    """Mine a real barrel, collect the stack and recover the very same container."""
    s.sync(f"tp {who} {x}.5 -60 5.5 0 31")
    select_item(s,c,who,"iron_axe")
    time.sleep(.68)
    c.click()
    time.sleep(1.25)
    screenshot(c,out/(tag.lower()+"-barrel.png"))
    keys(c,0x1b)
    time.sleep(.64)
    block_break(s,c,who,x,-60,7,tag+"_TAKE")
    poll(s,f'if data entity {who} Inventory[{{id:"minecraft:stone_bricks",count:{qty}}}] '
         f'if items entity {who} hotbar.* minecraft:barrel if block {x} -60 7 air',tag+"_GOT")
    select_item(s,c,who,"barrel")
    d.physical(s,c,who,x,7,"barrel",tag+"_REBUILT",f"unless items entity {who} hotbar.* minecraft:barrel")
    select_item(s,c,who,"stone_bricks")


def feed(s,c,qty):
    s.sync("tp ChrononTest 6.5 -58 5.1 180 68")
    time.sleep(1)
    for key,kind,label in (("2","coal","FUEL"),("3","cobblestone","RAW")):
        keys(c,key)
        time.sleep(.35)
        keys(c,*("Q",)*qty)
        remaining='if data entity ChrononTest Inventory[{id:"minecraft:'+kind+'",count:2}]' if qty==1 else \
                  "unless items entity ChrononTest hotbar.* minecraft:"+kind
        poll(s,'if data block 6 -60 4 Items[{id:"minecraft:'+kind+'",count:'+str(qty)+'}] '+remaining,label+str(qty))


def configure(s,a,b):
    mark(s,"TOGETHER","if entity @a[name=ChrononTest] if entity @a[name=ChrononTwo]")
    mark(s,"HOME_READY","if loaded 7 -60 4 if loaded 23 -60 7")
    position(s,EAST,535,5,"ARRIVE")
    poll(s,"if loaded 519 -60 7 if loaded 535 -60 7 if block 528 -61 7 waxed_copper_block","EAST_READY")
    s.sync("time set noon",LOCK,"setblock 6 -59 4 minecraft:hopper[facing=down]",
           "setblock 6 -59 5 minecraft:polished_andesite","give ChrononTest minecraft:iron_axe",
           "give ChrononTest minecraft:coal 3","give ChrononTest minecraft:cobblestone 3",
           "give ChrononTwo minecraft:iron_pickaxe","give ChrononTwo minecraft:iron_axe")
    time.sleep(1.5)
    mark(s,"KIT","if items entity ChrononTest hotbar.0 minecraft:iron_axe "
         "if items entity ChrononTest hotbar.1 minecraft:coal if items entity ChrononTest hotbar.2 minecraft:cobblestone "
         "if items entity ChrononTwo hotbar.0 minecraft:iron_pickaxe if items entity ChrononTwo hotbar.1 minecraft:iron_axe")
    for p,x in ((5,519),(6,535)):
        b.prepare(1)
        qa.issue(s,b,f"bind {p} {x} -60 7",f"bound={p} at={x},-60,7 line={p}")
        time.sleep(.55)
    mark(s,"BOUND","if loaded 535 -60 7 if block 535 -60 7 minecraft:gold_block")
    expect(s,b,"dispatch=0 off","K")
    select_port(s,b,6)
    first=observe(s,b,6,"D")
    check(first["now"]=="LIVE" and int(first["ready"])>=0,"first availability")
    close(b)
    expect(s,a,"dispatch=0 off","K")
    confirm(s,a,"grid=0 recipe=stone","2")
    keys(a,*([0x09]*7),"1",0x0d)
    confirm(s,a,SPLIT,"J")
    v=observe(s,a,0,"D")
    check(v["state"]=="POWER","intake lock")
    expect(s,a,SPLIT,"D")
    select_port(s,a,4)
    expect(s,b,SPLIT,"K")
    select_port(s,b,6)
    # Both players preview their own outlet. Post the two confirmations together.
    pos=len(s.read())
    for c in (a,b):
        c.prepare(1)
        keys(c,"F","H")
    check("LIVE reply " not in s.read()[pos:],"premature write")
    for bits in (1,0xc0000001):
        for c in (a,b):
            handle=c.window()
            check(handle and c.user.PostMessageW(handle,0x100 if bits==1 else 0x101,0x0d,
                  bits|(c.user.MapVirtualKeyW(0x0d,0)<<16)),"paired Enter")
        time.sleep(.095)
    for p in (4,6): s.wait("LIVE reply dispatch="+str(p)+" "+COLLECT,start=pos,timeout=8)
    time.sleep(.6)
    close(a)
    close(b)
    relocate_cable(s,b)
    feed(s,a,1)
    mark(s,"HELD","if block 7 -60 5 redstone_block unless items block 24 -60 7 container.* * "
         "unless items block 536 -60 7 container.* *")
    s.sync("setblock 7 -60 5 air")
    poll(s,'if data block 24 -60 7 Items[{id:"minecraft:stone_bricks",count:1}] '
         'unless items block 536 -60 7 container.* *',"WEST_WON")
    expect(s,b,SPLIT,"K")
    select_port(s,b,6)
    v=observe(s,b,6,"D")
    check(v["winner"]=="4" and v["stock"]=="0,0","loser sees winner")
    close(b)
    expect(s,a,SPLIT,"K")
    select_port(s,a,4)
    confirm(s,a,"outlet=4 direct","X")
    close(a)


def standby(s,a,b,out):
    take(s,a,WEST,24,1,"WEST",out)
    d.physical(s,a,WEST,27,5,"stone_bricks","WEST_BRICK","unless items entity ChrononTest hotbar.* minecraft:stone_bricks")
    # Full physical output while locked. Use only dummy items that the harness itself can remove.
    s.sync(LOCK,GATE,*[f"item replace block 536 -60 7 container.{i} with minecraft:dirt 1" for i in range(27)])
    feed(s,a,2)
    s.sync("setblock 7 -60 5 air")
    s.wait(",0,0,4,99999999,1,0,-1,0,4,1,1,0,1,1,0,1",start=0,timeout=18)
    expect(s,b,SPLIT,"K")
    select_port(s,b,6)
    observe(s,b,6,"D")
    await_view(s,b,6,now="LIVE",state="POWER",stock="2,0",out=-1)
    mark(s,"BOTH_PAID","unless items block 6 -60 4 container.* * if items block 536 -60 7 container.26 minecraft:dirt")
    s.sync("setblock 535 -60 6 air")
    await_view(s,b,6,state="OPEN",stock="2,0",out=-3)
    mark(s,"FULL","if items block 536 -60 7 container.0 minecraft:dirt "
         "unless items block 536 -60 7 container.* minecraft:stone_bricks")
    close(b)
    pos=position(s,EAST,0,0,"NETHER","the_nether",128)
    moved(s,6,"CHUNK",pos)
    unloaded(s,pos,32,33)
    poll(s,"unless loaded 535 -60 7 unless loaded 519 -60 7","GONE")
    # Keep the same offline plant and two players. No reads, one player, then both.
    time.sleep(2)
    notice(s,"QUIET")
    time.sleep(5)
    notice(s,"QUIET_END")
    expect(s,a,SPLIT,"K")
    select_port(s,a,6)
    observe(s,a,6,"D")
    await_view(s,a,6,now="OFFLINE",state="CHUNK",stock="2,0",sim=0,loaded=0)
    notice(s,"SINGLE")
    for _ in range(10):
        v=observe(s,a,6,quiet=True)
        check(v["now"]=="OFFLINE" and v["stock"]=="2,0","single observed a wakeup")
        time.sleep(.35)
    notice(s,"SINGLE_END")
    expect(s,b,SPLIT,"K")
    select_port(s,b,6)
    observe(s,b,6,"D")
    notice(s,"PAIRED")
    for _ in range(10):
        for c in (a,b):
            v=observe(s,c,6,quiet=True)
            check(v["now"]=="OFFLINE" and v["stock"]=="2,0","paired observed a wakeup")
            time.sleep(.12)
    notice(s,"PAIRED_END")
    mark(s,"ASLEEP","unless loaded 535 -60 7 unless loaded 519 -60 7")
    close(b)
    time.sleep(10.6)
    screenshot(a,out/"offline.png")
    pos=position(s,EAST,535,4,"RETURN")
    v=await_view(s,a,6,now="LIVE",state="OPEN",stock="2,0",out=-3,fresh="KNOWN")
    check(int(v["ready"])>=0,"arrival")
    moved(s,6,"OPEN",pos)
    poll(s,"if loaded 535 -60 7 if block 536 -60 7 minecraft:barrel","REMOTE_READY")
    close(a)
    # The warehouse remains authoritative after its producer and the near output unload.
    pos=position(s,WEST,523,5,"VISIT")
    moved(s,0,"CHUNK",pos)
    unloaded(s,pos,0,1)
    poll(s,"unless loaded 7 -60 4 unless loaded 23 -60 7","WEST_GONE")
    expect(s,a,SPLIT,"K")
    observe(s,a,0,"D")
    await_view(s,a,0,state="CHUNK",now="OFFLINE",stock="2,0")
    close(a)
    # Before removing the dummies, check all 27. The fixture never clears a real product.
    for i in range(0,27,9):
        mark(s,"DUMMY_"+str(i)," ".join(f"if items block 536 -60 7 container.{k} minecraft:dirt" for k in range(i,i+9)))
    s.sync(GATE,*[f"item replace block 536 -60 7 container.{i} with minecraft:air" for i in range(27)])
    mark(s,"UNTOUCHED","unless items block 536 -60 7 container.* * unless loaded 7 -60 4")
    s.sync("setblock 535 -60 6 air")
    poll(s,'if data block 536 -60 7 Items[{id:"minecraft:stone_bricks",count:2}] '
         'unless loaded 7 -60 4',"EAST_PAID")
    expect(s,b,SPLIT,"K")
    select_port(s,b,6)
    v=observe(s,b,6,"D")
    check(v["winner"]=="6" and v["bank"]=="4" and v["stock"]=="0,0","last withdrawal")
    time.sleep(10.6)
    screenshot(b,out/"delivered.png")
    close(b)
    take(s,b,EAST,536,2,"EAST",out)
    d.physical(s,b,EAST,539,5,"stone_bricks","EAST_BRICK",
               'if data entity ChrononTwo Inventory[{id:"minecraft:stone_bricks",count:1}]')
    position(s,WEST,7,6,"WEST_BACK")
    poll(s,"if loaded 7 -60 4 if block 27 -60 5 stone_bricks","WEST_PROOF")


def goods(s,label):
    poll(s,'if data entity ChrononTwo Inventory[{id:"minecraft:stone_bricks",count:1}] '
         'if loaded 535 -60 7 unless items block 536 -60 7 container.* * '
         'if block 539 -60 5 minecraft:stone_bricks if block 528 -61 7 minecraft:waxed_copper_block',label)


def check_visit(s,c,label):
    goods(s,label)
    expect(s,c,SPLIT,"K")
    select_port(s,c,6)
    v=observe(s,c,6,"D")
    check(v["winner"]=="6" and v["bank"]=="4" and v["stock"]=="0,0","retained receipt")
    await_view(s,c,6,state="OPEN",now="LIVE",fresh="KNOWN")
    close(c)


def save(s,out,tag):
    world=s.home/"world"
    qa.qa.runtime(s.home).checked(s.home,True)
    for region in (0,1):
        blocks=nbt.region((world/f"region/r.{region}.0.mca").read_bytes())
        for x in (0,1):
            (out/f"{tag}-{region*32+x}.bin").write_bytes(blocks[x])
    shutil.copyfile(world/"data/command_storage_chronon.dat",out/(tag+".dat"))
    roles=[]
    for file in (world/"playerdata").glob("*.dat"):
        data=nbt.compound(gzip.decompress(file.read_bytes()))
        pick=any(v[b"id"][1]==b"minecraft:iron_pickaxe" for v in data[b"Inventory"][1][1])
        role="east" if pick else "west"
        check(role not in roles,"player inventory")
        roles.append(role)
        (out/(tag+"-"+role+".nbt")).write_bytes(d.inventory_cut(data))
    check(set(roles)=={"west","east"},"both players")
    rows=re.findall(r"(?:LIVE (?:module=|tickHook=|activity=|reply |burn=|motor=|power=|move=|depot=|ready |dispatch=|"
                    r"relay=|pipes=|signal=|site=|handler=|playerTicket=)|\[Server\] VERIFIED_|Chronon(?:Test|Two) (?:joined|left) the game|"
                    r"The time is \d+|Teleported Chronon(?:Two|Test) to |All dimensions are saved)[^\r\n]*",s.read())
    (out/(tag+".txt")).write_text("\n".join(rows)+"\n",encoding="ascii",newline="\n")


def play(t,home,out):
    with TimedServer(home,t.args.port,"visit") as s:
        with ExitStack() as west:
            with ExitStack() as east:
                pair=t.join(s,(west,WEST,"west"),(east,EAST,"east"))
                configure(s,pair[WEST],pair[EAST])
                standby(s,pair[WEST],pair[EAST],out)
                leaving=len(s.read())
            a=pair[WEST]
            moved(s,6,"CHUNK",leaving)
            unloaded(s,leaving,32,33)
            expect(s,a,SPLIT,"K")
            select_port(s,a,6)
            observe(s,a,6,"D")
            await_view(s,a,6,now="OFFLINE",state="CHUNK")
            close(a)
            mark(s,"DISCONNECTED","unless loaded 535 -60 7 if loaded 7 -60 4")
            with ExitStack() as back:
                b=t.join(s,(back,EAST,"reconnect"))[EAST]
                check_visit(s,b,"RECONNECTED")
        s.sync("chronon","save-all flush")
    save(s,out,"visit")
    print("Retained the last physical brick through a real disconnect",flush=True)
    with TimedServer(home,t.args.port,"cold") as s:
        with ExitStack() as west:
            with ExitStack() as east:
                pair=t.join(s,(west,WEST,"cold-west"),(east,EAST,"cold-east"))
                a,b=pair[WEST],pair[EAST]
                poll(s,"if block 27 -60 5 stone_bricks if block 24 -60 7 barrel "
                     "unless items block 24 -60 7 container.* *","WEST_COLD")
                check_visit(s,b,"EAST_COLD")
                expect(s,a,SPLIT,"K")
                select_port(s,a,6)
                v=observe(s,a,6,"D")
                check(v["winner"]=="6" and v["stock"]=="0,0","shared receipt")
                close(a)
                select_item(s,b,EAST,"stone_bricks")
                d.physical(s,b,EAST,540,5,"stone_bricks","SECOND",
                           "unless items entity ChrononTwo hotbar.* minecraft:stone_bricks "
                           "unless items entity ChrononTwo inventory.* minecraft:stone_bricks "
                           "unless items block 536 -60 7 container.* *")
                s.sync("tp ChrononTwo 539.5 -60 2.5 0 23","time set noon")
                time.sleep(10.6)
                screenshot(b,out/"built.png")
        s.sync("chronon","save-all flush")
    save(s,out,"cold")
    print("Both survivors checked cold restart and spent the last product",flush=True)


def sources():
    files=[Path(__file__),PROBE,Path(build.__file__),Path(__file__).with_name("client12_tests.py"),
           build.RELEASE.parent/"Install Chronon Demo12.cmd",*sorted(build.SRC.parent.rglob("*.java"))]
    return d.sources()|host.sources()|{path.relative_to(lab.ROOT).as_posix():lab.digest(path) for path in files}


def run(args):
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        root=Path(temp)/"远厂 QA"/".minecraft"
        profile=install(root,args.client,args.version,args.installer.resolve())
        if args.install_only: return
        d.libraries(root,profile,args.minecraft)
        home=Path(temp)/"world12"
        server=host.install(home)
        witness(home.parent)
        subprocess.run(qa.invoke(home,"--prepare","--port",str(args.port)),check=True)
        check("Unmarked all force loaded chunks" in (home/"prepare.log").read_text(encoding="utf8"),"seed tickets")
        t=Trial(root,profile,args)
        with patch.multiple(d,ID=ID,LIB=LIB),patch.object(client,"Client",TimedClient),patch.object(qa,"ORDER",d.factory.ORDER):
            try:
                play(t,home,out)
            except Exception:
                for log in home.glob("*.log"):
                    if log.name=="prepare.log": continue
                    raw=log.read_text(encoding="utf8",errors="replace")
                    for entry in raw.splitlines():
                        if any(pattern in entry for pattern in ("Error:","Exception:","Caused by:","Encountered an unexpected")):
                            print(entry[:240],flush=True)
                    lines=re.findall(r"(?:LIVE (?:move=|reply |dispatch=|relay=|pipes=|signal=)|"
                                     r"\[Server\] VERIFIED_|Unknown or incomplete|<--\[HERE\])[^\r\n]*",
                                     raw)
                    (out/("failed-"+log.name+".txt")).write_text("\n".join(lines),encoding="utf8")
                raise
        java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
        record=dict(profile=ID,port=args.port,installer=lab.digest(args.installer),
                    game=client.CLIENT,vanillaJson=qa.VERSION,java=java.splitlines(),os=platform.system(),
                    platform=platform.version(),python=platform.python_version(),
                    entry=lab.digest(root/"libraries"/LIB),witness=lab.digest(home.parent/"witness.jar"),
                    server=server,clients=t.clients,
                    sources=sources(),files=lab.manifest(out))
        (out/"manifest.json").write_text(json.dumps(record,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("minecraft","client","version"): parser.add_argument(arg,type=Path)
    parser.add_argument("--installer",type=Path,default=build.RELEASE)
    parser.add_argument("--port",type=int,default=25738)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--install-only",action="store_true")
    run(parser.parse_args())
