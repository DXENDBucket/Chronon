"""Install into a throwaway .minecraft, then test the installed entry point against Demo 9 on Windows."""
import argparse
import ctypes as ct
from ctypes import wintypes as w
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from unittest.mock import patch
from zipfile import ZipFile

import client_installer as build
import loader_runtime
import power216_runs as qa
from power216_runs import lab,client,check

ID="1.21.1-Chronon-Demo9.1"
LIB="dev/chronon/chronon-client/0.9.1/chronon-client-0.9.1.jar"


def install(root,jar,version,package):
    base=root/"versions/1.21.1"
    base.mkdir(parents=True)
    library=root/"libraries"/LIB
    library.parent.mkdir(parents=True)
    shutil.copyfile(jar,base/"1.21.1.jar")
    shutil.copyfile(version,base/"1.21.1.json")
    check(client.sha1(jar)==client.CLIENT and client.sha1(version)==qa.VERSION,"pinned game")
    target=root/"versions"/ID
    previous=root/"versions/1.21.1-Chronon-Demo9/fixture"
    previous.parent.mkdir()
    previous.write_bytes(b"original Demo 9")
    marker=root/"launcher_profiles.json"
    marker.write_bytes(b"do not parse or replace")
    cmd=[lab.BIN/"java","-Dstderr.encoding=UTF-8","-Dstdout.encoding=UTF-8","-Duser.home="+str(root.parent/"empty"),"-jar",package,"--install",root,"--offline"]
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
    check(previous.read_bytes()==b"original Demo 9","replaced previous version")
    digests=lab.manifest(root)
    reject("已有 "+ID)
    check(lab.manifest(root)==digests and marker.read_bytes()==b"do not parse or replace","mutated install")
    profile=target/(ID+".json")
    spec=json.loads(profile.read_text(encoding="utf8"))
    expected=json.loads(version.read_text(encoding="utf8"))
    expected["id"]=ID
    expected["mainClass"]="dev.chronon.client.Bootstrap"
    argv=expected["arguments"]["game"]
    argv[argv.index("--versionType")+1]="Chronon Demo 9"
    extra=spec["libraries"].pop(0)
    check(expected==spec and client.sha1(target/(ID+".jar"))==client.CLIENT,"profile")
    entry=extra["downloads"]["artifact"]
    check(entry["path"]==LIB and entry["sha1"]==client.sha1(library) and
          entry["size"]==library.stat().st_size and extra["name"]=="dev.chronon:chronon-client:0.9.1","library")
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


def play(root,profile,home,mc,port):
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
    c.cmd+=' --versionType "Chronon Demo 9"'
    check(spec["mainClass"] in c.cmd and str(root/"libraries"/LIB) in c.cmd,"installed command")
    with qa.Live(home,port,"join","--wave") as s:
        check("LIVE wave constructors=2" in s.read(),"hook")
        with c:
            logfile=folder/"logs/latest.log"
            until=time.monotonic()+150
            handle=None
            in_game=False
            while True:
                check(not c.exited(90) and time.monotonic()<until,"game startup timed out")
                check(not floating_splash(c),"unexpected separate splash window")
                hwnd=c.window()
                if hwnd:
                    if handle is None: handle=hwnd.value
                    check(handle==hwnd.value,"game window replaced")
                if not logfile.exists(): continue
                log=logfile.read_text(encoding="utf8",errors="replace")
                check("Chronon overlay disabled" not in log and "Chronon display unavailable" not in log,"overlay")
                if "Chronon loading in game " in log and "Chronon loading complete frames=" not in log:
                    in_game=in_game or bool(hwnd)
                if "Chronon loading complete frames=" in log:
                    frames=int(log.split("Chronon loading complete frames=")[1].splitlines()[0])
                    check(in_game and frames>=2,"no animated loading overlay")
                    break
            print("Native loading frames",frames,flush=True)
            s.wait("ChrononTest joined the game",timeout=160)
            time.sleep(4)
            check(c.window() and c.window().value==handle and not floating_splash(c),"game window")
            qa.issue(s,c,"grid 0","grid=0 recipe=auto")
            qa.issue(s,c,"recipe 0 stone","grid=0 recipe=stone")
            time.sleep(1)
        s.wait("ChrononTest left the game",timeout=30)
        log=(folder/"logs/latest.log").read_text(encoding="utf8",errors="replace")
        check(all("[Chronon] grid=0 recipe="+mode in log for mode in ("auto","stone")),"client responses")
    with qa.Live(home,port,"cold") as s:
        check("LIVE wave" not in s.read() and "grid=0 recipe=stone" in s.sync("chronon grid 0"),"cold switch")
    qa.qa.runtime(home).checked(home,True)
    return c.info


def run(args):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as work:
        root=Path(work)/"时子 QA"/".minecraft"
        profile=install(root,args.client,args.version,args.installer.resolve())
        print("Verified pinned installation and three rejection cases",flush=True)
        home=Path(work)/"production"
        server=loader_runtime.install(home)
        subprocess.run(qa.invoke(home,"--prepare"),check=True)
        result=play(root,profile,home,args.minecraft,args.port)
        print(json.dumps(dict(profile=ID,installer=lab.digest(args.installer),entry=lab.digest(root/"libraries"/LIB),
                              server=server["chronon.jar"],client=result,checked=["same GLFW window","loading","join","grid","recipe","cold"]),
                         indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--installer",type=Path,default=build.RELEASE)
    p.add_argument("--port",type=int,default=25598)
    run(p.parse_args())
