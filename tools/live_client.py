"""Unmodified local 1.21.1 QA client, isolated Windows desktop, no launcher profile or user input."""
import ctypes as ct
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time
import uuid

import loader_live as build
from loader_live import check,lab

VERSION="467f556e32880aa59b8eb2d209e83d96202cf94a"
CLIENT="30c73b1c5da787909b2f73340419fdf13b9def88"
PLAYER="ChrononTest"


def sha1(path):
    return hashlib.sha1(path.read_bytes()).hexdigest()


def runtime(folder,mc,client,version,port):
    check(os.name=="nt" and 1024<=port<=65535,"Windows local test only")
    check(sha1(version)==VERSION and sha1(client)==CLIENT,"wrong vanilla files")
    spec=json.loads(version.read_text(encoding="utf8"))
    jars=[]
    for lib in spec["libraries"]:
        a=lib["downloads"]["artifact"]
        if any(rule.get("os",{}).get("name","windows")!="windows" for rule in lib.get("rules",[])):
            continue
        if "natives-windows-" in a["path"]:
            continue
        p=mc/"libraries"/a["path"]
        check(sha1(p)==a["sha1"],"client dependency "+a["path"])
        jars.append(p)
    index=mc/"assets/indexes/17.json"
    check(index.is_file(),"missing local assets")
    # Use only a fresh game directory. No player tokens, accounts, options or server lists.
    folder.mkdir(parents=True,exist_ok=False)
    (folder/"options.txt").write_text("version:3955\nskipMultiplayerWarning:true\nonboardAccessibility:false\n"
        "tutorialStep:none\nfullscreen:false\npauseOnLostFocus:false\nrenderDistance:3\nsimulationDistance:5\n"
        "maxFps:30\nsoundCategory_master:0.0\nshowAutosaveIndicator:false\n",encoding="ascii")
    cp=os.pathsep.join(str(p.resolve()) for p in [*jars,client])
    cmd=[lab.BIN/"javaw.exe","-Xmx2G","-Dfile.encoding=UTF-8","-cp",cp,spec["mainClass"],
         "--version","1.21.1","--gameDir",folder,"--assetsDir",mc/"assets","--assetIndex","17",
         "--username",PLAYER,"--uuid","894d8a537f15495491d47615b33090ae","--accessToken","0",
         "--userType","legacy","--width","854","--height","480","--quickPlayMultiplayer","127.0.0.1:"+str(port)]
    return subprocess.list2cmdline(cmd),dict(jar=CLIENT,version=VERSION,libraries=len(jars),assets=sha1(index))


class Startup(ct.Structure):
    _fields_=[("cb",w.DWORD),("reserved",w.LPWSTR),("desktop",w.LPWSTR),("title",w.LPWSTR),
              ("coords",w.DWORD*7),("flags",w.DWORD),("show",w.WORD),("size",w.WORD),
              ("data",ct.c_void_p),("stdin",w.HANDLE),("stdout",w.HANDLE),("stderr",w.HANDLE)]


class Child(ct.Structure):
    _fields_=[("process",w.HANDLE),("thread",w.HANDLE),("pid",w.DWORD),("tid",w.DWORD)]


class Client:
    """Send mouse messages only to our child's GLFW window on a new, never switched desktop."""
    def __init__(self,folder,mc,client,version,port):
        self.folder=folder
        self.cmd,self.info=runtime(folder,mc,client,version,port)
        self.kernel=ct.WinDLL("kernel32",use_last_error=True)
        self.user=ct.WinDLL("user32",use_last_error=True)
        self.child=Child()
        self.desktop=None

    def __enter__(self):
        name="ChrononQA"+uuid.uuid4().hex
        make=self.user.CreateDesktopW
        make.restype=w.HANDLE
        make.argtypes=[w.LPCWSTR,w.LPCWSTR,ct.c_void_p,w.DWORD,w.DWORD,ct.c_void_p]
        self.desktop=make(name,None,None,0,0x1ff,None)
        if not self.desktop: raise ct.WinError(ct.get_last_error())
        startup=Startup()
        startup.cb=ct.sizeof(Startup)
        startup.desktop=name
        create=self.kernel.CreateProcessW
        create.argtypes=[w.LPCWSTR,w.LPWSTR,ct.c_void_p,ct.c_void_p,w.BOOL,w.DWORD,ct.c_void_p,
                         w.LPCWSTR,ct.POINTER(Startup),ct.POINTER(Child)]
        if not create(None,ct.create_unicode_buffer(self.cmd),None,None,False,0,None,str(self.folder),
                      ct.byref(startup),ct.byref(self.child)):
            error=ct.get_last_error()
            self.user.CloseDesktop(w.HANDLE(self.desktop))
            raise ct.WinError(error)
        return self

    def window(self):
        target=[]
        @ct.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        def visit(hwnd,unused):
            pid=w.DWORD()
            self.user.GetWindowThreadProcessId(w.HWND(hwnd),ct.byref(pid))
            if pid.value==self.child.pid:
                title=ct.create_unicode_buffer(128)
                self.user.GetClassNameW(w.HWND(hwnd),title,128)
                if title.value.startswith("GLFW"): target.append(hwnd)
            return True
        self.user.EnumDesktopWindows(w.HANDLE(self.desktop),visit,0)
        return w.HWND(target[0]) if target else None

    def click(self):
        handle=self.window()
        check(handle is not None,"isolated GLFW window")
        for msg,button in [(0x204,2),(0x205,0)]:
            check(self.user.PostMessageW(handle,msg,button,0),"test mouse event")
            time.sleep(.085)

    def key(self,code):
        handle=self.window()
        check(handle is not None,"isolated GLFW key target")
        scan=self.user.MapVirtualKeyW(code,0)<<16
        for msg,bits in ((0x100,1),(0x101,0xc0000001)):
            check(self.user.PostMessageW(handle,msg,code,bits|scan),"test key")
            time.sleep(.08)

    def demo(self):
        self.key(0x54)  # open chat, then enter just the public demo command
        time.sleep(.3)
        for c in "/chronon demo":
            check(self.user.PostMessageW(self.window(),0x102,ord(c),1),"test chat")
        time.sleep(.3)
        self.key(0x0d)

    def exited(self,ms=0):
        return self.kernel.WaitForSingleObject(w.HANDLE(self.child.process),ms)==0

    def __exit__(self,*exc):
        handle=self.window()
        if handle: self.user.PostMessageW(handle,0x10,0,0)
        if not self.exited(15000):
            self.kernel.TerminateProcess(w.HANDLE(self.child.process),1)
            self.exited(5000)
        self.kernel.CloseHandle(w.HANDLE(self.child.thread))
        self.kernel.CloseHandle(w.HANDLE(self.child.process))
        self.user.CloseDesktop(w.HANDLE(self.desktop))


# Shared launch boundary. All unattended clients, including Demo QA, must go through it.
from qa_pointer import protect
Client=protect(Client)
