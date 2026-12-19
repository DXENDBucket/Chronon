"""Check a fresh installed profile and exercise its real workshop screen on an isolated Windows desktop."""
import argparse
import ctypes as ct
from ctypes import wintypes as w
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch
from zipfile import ZipFile

import client_installer as build
import factory222_runs as factory
import loader_runtime
import power216_runs as qa
from power216_runs import lab,client,check

ID="1.21.1-Chronon-Demo10"
LIB="dev/chronon/chronon-client/0.10.0/chronon-client-0.10.0.jar"


def install(root,jar,version,package):
    base=root/"versions/1.21.1"
    base.mkdir(parents=True)
    library=root/"libraries"/LIB
    library.parent.mkdir(parents=True)
    shutil.copyfile(jar,base/"1.21.1.jar")
    shutil.copyfile(version,base/"1.21.1.json")
    check(client.sha1(jar)==client.CLIENT and client.sha1(version)==qa.VERSION,"pinned game")
    target=root/"versions"/ID
    legacy=build.RELEASE.with_name("chronon-installer-1.21.1-demo9.jar")
    previous=root/"versions/1.21.1-Chronon-Demo9.1"
    marker=root/"launcher_profiles.json"
    marker.write_bytes(b"do not parse or replace")
    cmd=[lab.BIN/"java","-Dstderr.encoding=UTF-8","-Dstdout.encoding=UTF-8","-Duser.home="+str(root.parent/"empty"),"-jar",package,"--install",root,"--offline"]
    subprocess.run([legacy if arg==package else arg for arg in cmd],check=True)
    check(previous.is_dir(),"previous installation")
    old=lab.manifest(root)
    def reject(reason):
        run=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        check(run.returncode!=0 and reason.encode("utf8") in run.stderr,"refuse "+reason)
    library.write_bytes(b"conflict")
    reject("已有不同")
    check(not target.exists() and library.read_bytes()==b"conflict","library collision")
    library.unlink()
    v=base/"1.21.1.json"
    v.write_bytes(b"!"+v.read_bytes()[1:])
    reject("未找到匹配")
    check(not target.exists() and not library.exists(),"tampered metadata")
    shutil.copyfile(version,v)
    subprocess.run(cmd,check=True)
    digests=lab.manifest(root)
    check(all(digests.get(k)==v for k,v in old.items()),"replaced previous version")
    reject("已有 "+ID)
    check(lab.manifest(root)==digests and marker.read_bytes()==b"do not parse or replace","mutated install")
    profile=target/(ID+".json")
    spec=json.loads(profile.read_text(encoding="utf8"))
    expected=json.loads(version.read_text(encoding="utf8"))
    expected["id"]=ID
    expected["mainClass"]="dev.chronon.client.Bootstrap"
    argv=expected["arguments"]["game"]
    argv[argv.index("--versionType")+1]="Chronon Demo 10"
    extra=spec["libraries"].pop(0)
    check(expected==spec and client.sha1(target/(ID+".jar"))==client.CLIENT,"profile")
    entry=extra["downloads"]["artifact"]
    check(entry["path"]==LIB and entry["sha1"]==client.sha1(library) and
          entry["size"]==library.stat().st_size and extra["name"]=="dev.chronon:chronon-client:0.10.0","library")
    with ZipFile(package) as archive:
        check(library.read_bytes()==archive.read("chronon-client.jar"),"client entry")
    # A manual uninstall moves the entire profile aside. Never discard launcher-owned data.
    save=target/"saves/fixture/marker"
    save.parent.mkdir(parents=True)
    save.write_bytes(b"keep")
    retained=root.parent/"backed-up-version"
    sandbox=root.parent.resolve()
    check(target.resolve().is_relative_to(sandbox) and retained.resolve().is_relative_to(sandbox) and
          not retained.exists(),"isolated profile")
    target.rename(retained)
    subprocess.run(cmd,check=True)
    check(lab.manifest(root)==digests and (retained/"saves/fixture/marker").read_bytes()==b"keep",
          "reinstall and preserve old saves")
    return profile


def floating_splash(c):
    seen=[]
    @ct.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    def visit(hwnd,unused):
        pid=w.DWORD()
        c.user.GetWindowThreadProcessId(w.HWND(hwnd),ct.byref(pid))
        if pid.value==c.child.pid and c.user.IsWindowVisible(hwnd):
            name=ct.create_unicode_buffer(128)
            c.user.GetClassNameW(w.HWND(hwnd),name,128)
            if name.value.startswith("SunAwtWindow"):
                seen.append(True)
        return True
    c.user.EnumDesktopWindows(w.HANDLE(c.desktop),visit,0)
    return bool(seen)


def screenshot(c,destination):
    # Minecraft's own F2 screenshot is the actual framebuffer of our throwaway game.
    previous=set((c.folder/"screenshots").glob("*.png"))
    c.key(0x71)
    for _ in range(100):
        time.sleep(.1)
        new=set((c.folder/"screenshots").glob("*.png"))-previous
        if not new: continue
        image=new.pop().read_bytes()
        if image.endswith(b"IEND\xaeB\x60\x82"):
            with destination.open("xb") as dst: dst.write(image)
            return
    raise ValueError("missing F2 screenshot")


def exercise(s,c,legacy,out):
    def keys(*buttons):
        for key in buttons: c.key(ord(key) if isinstance(key,str) else key)
    def expect(expected,*buttons):
        pos=len(s.read())
        keys(*buttons)
        s.wait("LIVE reply "+expected,start=pos,timeout=8)
        time.sleep(.42)
        print("Verified",expected,flush=True)
    def confirm(expected,key):
        pos=len(s.read())
        keys(key)
        time.sleep(.25)
        check("LIVE reply " not in s.read()[pos:],"write before confirmation")
        expect(expected,0x0d)
    check("LIVE reply " not in s.read(),"unsolicited command at login")
    s.sync("tp ChrononTest 7.5 -59 7.5 -90 17","time set noon")
    expect("line=0 " if legacy else "dispatch=0 off","K")
    pos=len(s.read())
    keys("4",0x1b)
    check("LIVE reply " not in s.read()[pos:],"cancelled write escaped preview")
    confirm("grid=0 recipe=stone","2")
    if not legacy:
        confirm("dispatch=0 split 0 4 7 8 a=0,0,0 b=0,0,0 next=0","J")
        keys(0x09,0x09,"3",0x0d)
        confirm("grid=0 recipe=stone charge=0/16 supply=3(0)/0(0)","M")
        # Only raw materials and camera placement use console scaffolding.
        # The survival client controls the recipe, electrical routing and outputs.
        s.sync("item replace block 6 -60 12 container.0 with minecraft:coal 4",
               "item replace block 6 -60 4 container.0 with minecraft:coal 3",
               "item replace block 6 -60 4 container.1 with minecraft:cobblestone 3",
               "item replace block 6 -60 4 container.2 with minecraft:cobbled_deepslate 2")
        s.wait(",0,0,4,7,8,0,1,1,0,1,2,0,8,1,0,8",start=pos,timeout=16)
        time.sleep(1.3)
        expect("dispatch=0 split 0 4 7 8 a=2,0,8 b=1,0,8 next=4","R")
        expect("bank=4 slot=7 stone,slate,cap=1,0,8","I")
        # Allow transient vanilla chat lines to fade. No change to client chat handling.
        time.sleep(10.7)
        screenshot(c,out/"workshop.png")
        keys(0x09,"2")
        expect("dispatch=2 off",0x0d)
        keys("F")
        confirm("dispatch=2 collect 0 4 7 stone a=2,0,8 b=1,0,8 next=0","H")
        factory.poll(s,'if data block 8 -60 2 Items[{id:"minecraft:stone_bricks",count:3}]',"COLLECTED")
        expect("bank=4 slot=7 stone,slate,cap=0,0,0","I")
        confirm("outlet=2 direct","X")
    else:
        expect("bank=4 slot=7 stone,slate,cap=0,0,0","I")
        screenshot(c,out/"workshop.png")
    keys("K")
    time.sleep(.4)
    qa.issue(s,c,"grid 0","grid=0 recipe=stone")
    time.sleep(.5)


class Vanilla(qa.qa.Server):
    """Use the original seed classpath in a fresh world with no Chronon agent."""
    def __enter__(self):
        runtime=qa.qa.runtime(self.home)
        runtime.verify(self.home)
        runtime.properties(self.home,self.port)
        self.fd=self.log.open("wb")
        self.proc=subprocess.Popen([lab.BIN/"java","@seed.args"],cwd=self.home,stdin=subprocess.PIPE,
                                   stdout=self.fd,stderr=subprocess.STDOUT,text=True,encoding="ascii")
        try:
            self.wait("Done (",timeout=120)
        except BaseException:
            self.__exit__(True,None,None)
            raise
        return self

    def __exit__(self,*exc):
        super().__exit__(True,None,None)
        if exc[0] is None:
            check(self.proc.returncode==0 and "All dimensions are saved" in self.read() and
                  "LIVE ready" not in self.read(),"isolated vanilla server")


def play(root,profile,home,mc,port,legacy,plain,out):
    # Resolve all ordinary assets read-only from the existing cache, plus the installed library.
    spec=json.loads(profile.read_text(encoding="utf8"))
    game=profile.with_suffix(".jar")
    for lib in spec["libraries"][1:]:
        a=lib["downloads"]["artifact"]
        if any(rule.get("os",{}).get("name","windows")!="windows" for rule in lib.get("rules",[])): continue
        if "natives-windows-" in a["path"]: continue
        dest=root/"libraries"/a["path"]
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(mc/"libraries"/a["path"],dest)
    index=Path("assets/indexes/17.json")
    (root/index).parent.mkdir(parents=True)
    shutil.copyfile(mc/index,root/index)
    folder=root.parent/"fresh player"
    with patch.object(client,"VERSION",client.sha1(profile)):
        c=client.Client(folder,root,game,profile,port)
    c.cmd=c.cmd.replace(str(root/"assets"),str(mc/"assets")).replace("--version 1.21.1","--version "+ID)
    c.cmd=c.cmd.replace("--width 854 --height 480","--width 1280 --height 800")
    c.cmd+=' --versionType "Chronon Demo 10"'
    with (folder/"options.txt").open("a",encoding="ascii") as stream:
        stream.write("lang:zh_cn\nguiScale:3\n")
    check(spec["mainClass"] in c.cmd and str(root/"libraries"/LIB) in c.cmd,"installed command")
    flags=["--wave"] if legacy else []
    with (Vanilla if plain else qa.Live)(home,port,"join",*flags) as s:
        check(("LIVE wave constructors=2" in s.read())==legacy,"hook")
        with c:
            logfile=folder/"logs/latest.log"
            until=time.monotonic()+150
            handle=None
            in_game=False
            while True:
                check(not c.exited(90) and time.monotonic()<until,"game startup timed out")
                check(not floating_splash(c),"unexpected separate splash window")
                hwnd=c.window()
                # GLFW may create an invisible helper window before the game window.
                if hwnd and c.user.IsWindowVisible(hwnd):
                    if handle is None: handle=hwnd.value
                    check(handle==hwnd.value,"game window replaced")
                if not logfile.exists(): continue
                log=logfile.read_text(encoding="utf8",errors="replace")
                check("Chronon overlay disabled" not in log and "Chronon display unavailable" not in log,"overlay")
                if "Chronon loading in game " in log and "Chronon loading complete frames=" not in log:
                    in_game=in_game or bool(hwnd and c.user.IsWindowVisible(hwnd))
                if "Chronon loading complete frames=" in log:
                    frames=int(log.split("Chronon loading complete frames=")[1].splitlines()[0])
                    check(in_game and frames>=2,"no animated loading overlay")
                    break
            print("Native loading frames",frames,flush=True)
            s.wait("ChrononTest joined the game",timeout=160)
            time.sleep(4)
            check(c.window() and c.window().value==handle and not floating_splash(c),"game window")
            try:
                if plain:
                    c.key(ord("K"))
                    time.sleep(.35)
                    screenshot(c,out/"workshop.png")
                    qa.command(c,"ChrononTest vanilla chat")
                    s.wait("ChrononTest vanilla chat",timeout=12)
                else:
                    exercise(s,c,legacy,out)
            except Exception:
                for line in logfile.read_text(encoding="utf8",errors="replace").splitlines():
                    if "Chronon workshop" in line or "[Chronon]" in line: print(line,flush=True)
                if not c.exited(): screenshot(c,out/"diagnostic.png")
                raise
        s.wait("ChrononTest left the game",timeout=30)
        log=(folder/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        if plain:
            check("Chronon workshop unavailable" not in log and "[Chronon]" not in log and
                  "/chronon " not in log and "<--[HERE]" not in log,"unsupported server commands")
            return dict(c.info,loadingFrames=frames,replies=[],framebuffer=lab.digest(out/"workshop.png"))
        check(all("[Chronon] grid=0 recipe="+mode in log for mode in ("auto","stone")),"client responses")
        replies=re.findall(r"\[Chronon\] ([^\r\n]*)",log)
        check("Chronon workshop unavailable" not in log and not any("recipe=pause" in r for r in replies),
              "workshop or cancel")
        if not legacy:
            for expected in ("grid=0 recipe=stone charge=12/16 supply=3(4)/0(12)",
                             "line=0 coal,rawStone,rawSlate,kiln,mill,bricks,slateBricks=0,0,2,0,0,0,0",
                             "bank=0 slot=7 stone,slate,cap=2,0,8","bank=0 slot=7 stone,slate,cap=0,0,0"):
                check(expected in replies,expected)
    with qa.Live(home,port,"cold") as s:
        cold=s.sync("chronon grid 0")
        check("LIVE wave" not in s.read() and "grid=0 recipe=stone" in cold,"cold switch")
        if not legacy:
            check("supply=3(4)/0(12)" in cold and
                  "dispatch=0 split 0 4 7 8 a=0,0,0 b=0,0,0 next=0" in s.sync("chronon dispatch 0"),
                  "cold electrical routing and split")
            qa.mark(s,"COLD_GOODS",'if data block 8 -60 2 Items[{id:"minecraft:stone_bricks",count:3}]')
    qa.qa.runtime(home).checked(home,True)
    return dict(c.info,loadingFrames=frames,replies=replies,framebuffer=lab.digest(out/"workshop.png"))


def run(args):
    args.output.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as work:
        root=Path(work)/"时子 QA"/".minecraft"
        profile=install(root,args.client,args.version,args.installer.resolve())
        print("Verified pinned installation and three rejection cases",flush=True)
        if args.install_only: return
        home=Path(work)/"production"
        server=(loader_runtime if args.legacy else factory.build).install(home)
        if not args.plain: subprocess.run(qa.invoke(home,"--prepare"),check=True)
        with patch.object(qa,"ORDER",qa.ORDER if args.legacy else factory.ORDER):
            result=play(root,profile,home,args.minecraft,args.port,args.legacy,args.plain,args.output)
        summary=json.dumps(dict(profile=ID,installer=lab.digest(args.installer),entry=lab.digest(root/"libraries"/LIB),
            server=server["seed.args" if args.plain else "chronon.jar"],demo="vanilla" if args.plain else 9 if args.legacy else 10,
            client=result,checked=["same GLFW window","loading","join","chat"]+
            (["unsupported command tree"] if args.plain else ["cancel","grid","recipe","stock","cold"])+
            ([] if args.legacy or args.plain else ["split","supply","collect","direct","3 physical stone bricks"])),indent=2)
        (args.output/"smoke.json").write_text(summary+"\n",encoding="utf8",newline="\n")
        print(summary)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--installer",type=Path,default=build.RELEASE)
    p.add_argument("--port",type=int,default=25621)
    p.add_argument("--output",type=Path,required=True,help="new folder for the F2 screenshot and report")
    mode=p.add_mutually_exclusive_group()
    mode.add_argument("--legacy",action="store_true",help="connect Demo 10 client to Demo 9 server with --wave")
    mode.add_argument("--plain",action="store_true",help="check K and ordinary chat on an unmodified vanilla server")
    p.add_argument("--install-only",action="store_true",help="stop before server build and game startup")
    run(p.parse_args())
