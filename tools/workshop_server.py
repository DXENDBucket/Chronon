"""Drive a disposable installed server. Public demo startup remains independent of this file."""
import importlib.util
from pathlib import Path
import re
import subprocess
import time

from loader_workshop import lab,check


def runtime(home):
    spec=importlib.util.spec_from_file_location("live_controller",home/"live.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Server:
    def __init__(self,home,port,label,*options):
        self.home=home
        self.port=port
        self.log=home/(label+".log")
        self.options=options
        self.barrier=0

    def __enter__(self):
        mod=runtime(self.home)
        mod.verify(self.home)
        check((self.home/"prepared").is_file(),"prepare first")
        mod.properties(self.home,self.port)
        self.fd=self.log.open("wb")
        self.proc=subprocess.Popen([lab.BIN/"java",*self.options,"@live.args"],cwd=self.home,stdin=subprocess.PIPE,
                                   stdout=self.fd,stderr=subprocess.STDOUT,text=True,encoding="ascii")
        try:
            if "-Dchronon.qa.vanilla=true" not in self.options:
                self.wait("LIVE ready",timeout=120)
            self.wait("Done (")
        except BaseException:
            self.__exit__(True,None,None)
            raise
        return self

    def read(self):
        return self.log.read_text(encoding="utf8",errors="replace")

    def wait(self,marker,start=0,timeout=45):
        until=time.monotonic()+timeout
        while True:
            text=self.read()[start:]
            if marker in text: return text
            if time.monotonic()>=until or self.proc.poll() is not None:
                raise RuntimeError(f"missing {marker} {self.log}\n"+self.read()[-1100:])
            time.sleep(.08)

    def send(self,*commands):
        print(*commands,sep="\n",file=self.proc.stdin,flush=True)

    def sync(self,*commands):
        self.barrier+=1
        key=f"LIVE_SYNC_{self.barrier}_"
        pos=len(self.read())
        self.send(*commands,"say "+key)
        return self.wait(key,start=pos,timeout=80)

    def __exit__(self,*exc):
        try:
            if self.proc.poll() is None:
                self.send("stop")
                self.proc.wait(timeout=120)
        finally:
            if self.proc.poll() is None:
                self.proc.kill()
                self.proc.wait(timeout=30)
            self.proc.stdin.close()
            self.fd.close()
        if exc[0] is None:
            text=self.read()
            check(self.proc.returncode==0 and "All dimensions are saved" in text and
                  not any(s in text for s in ("Failed to save","Failed to store","Exception in thread",
                  "Encountered an unexpected","Unknown or incomplete","<--[HERE]")),"failed server "+str(self.log))
            check([m[0] for m in re.findall(r"LIVE module=(\w+) provider=([\w.]+)",text)]==
                  ["press","breaker","panel","outlet"] and text.count("LIVE tickHook=1")==1,"module order")
