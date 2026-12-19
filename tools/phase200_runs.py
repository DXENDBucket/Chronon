"""Outer and nested tick probes on the unmodified 198 machine and command sequence."""
import argparse
from pathlib import Path
import os
import re
import subprocess
import tempfile
from unittest.mock import patch

import factory198_runs as prev
from factory198_runs import lab,base,check,modified

EXP=lab.ROOT/"experiments/200"
WATCH=EXP/"Scope.java"
C=EXP/"counter.c"
JOBS=[str(i)+k for i,pair in zip((1,0,2,3),("SP","PS","SP","PS")) for k in pair]
SITES=[
    ("root","server.MinecraftServer","tickServer"),
    ("children","server.MinecraftServer","tickChildren"),
    ("status","server.MinecraftServer","buildServerStatus"),
    ("level","server.level.ServerLevel","tick"),
    ("source","server.level.ServerChunkCache","tick"),
    ("chunks","server.level.ServerChunkCache","tickChunks"),
    ("distance","server.level.ServerChunkCache","runDistanceManagerUpdates"),
    ("unload","server.level.ChunkMap","processUnloads"),
    ("save","server.level.ChunkMap","save"),
    ("players","server.players.PlayerList","tick"),
    ("net","server.network.ServerConnectionListener","tick"),
    ("entities","world.level.entity.PersistentEntitySectionManager","tick"),
    ("blocks","world.level.Level","tickBlockEntities"),
    ("scheduled","world.ticks.LevelTicks","tick"),
    ("autosave","server.MinecraftServer","saveEverything"),
    ("func","server.ServerFunctionManager","tick"),
    ("ticks","server.level.ServerLevel","tickChunk")]


def sites():
    text=base.base.MAPPINGS.read_text(encoding="utf8")
    aliases=dict(re.findall(r"^([\w.$]+) -> ([\w.$]+):",text,re.M))
    def typ(t):
        if t in ("void","boolean","long","int"):
            return dict(void="V",boolean="Z",long="J",int="I")[t]
        return "L"+aliases.get(t,t).replace(".","/")+";"
    for name,cls,key in SITES:
        cls="net.minecraft."+cls
        block=re.split(r"\n[^ #\n]",text.split("\n"+cls+" -> ",1)[1],maxsplit=1)[0]
        (result,args,target),=re.findall(r"([\w.$]+) "+key+r"\(([^)]*)\) -> (\w+)",block)
        desc="("+"".join(typ(a) for a in args.split(",") if a)+")"+typ(result)
        yield f"{name} {aliases[cls].replace('.','/')} {target}{desc}"


def native(home):
    # Use a Windows SDK and MSVC x64 without changing the user's build environment.
    roots=list(map(Path,{os.environ["ProgramFiles(x86)"],os.environ["ProgramFiles"]}))
    vc=sorted(p for root in roots for p in root.glob("Microsoft Visual Studio/*/*/VC/Tools/MSVC/*")
              if (p/"bin/Hostx64/x64/cl.exe").exists())[-1]
    sdk=Path(os.environ["ProgramFiles(x86)"])/"Windows Kits/10"
    ver=sorted(p.name for p in (sdk/"Include").iterdir() if (p/"um/Windows.h").is_file())[-1]
    inc=[vc/"include",*(sdk/"Include"/ver/k for k in ("um","ucrt","shared"))]
    lib=[vc/"lib/x64",*(sdk/"Lib"/ver/k/"x64" for k in ("um","ucrt"))]
    subprocess.run([vc/"bin/Hostx64/x64/cl.exe","/nologo","/LD","/O2","/MT",
                    *["/I"+str(p) for p in inc],C,"/link","/OUT:counter.dll",
                    *["/LIBPATH:"+str(p) for p in lib],"kernel32.lib"],check=True,cwd=home)
    return vc.name,ver


raw_sources=prev.sources
raw_install=prev.install
raw_server=prev.Server


def sources():
    return raw_sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (WATCH,C,Path(__file__))}


def install(home):
    def enhance(paths,root,changes):
        first=modified(paths,root,changes)
        return modified([*first,prev.PROBE],root,{
            "Agent.java":[("        jvm.addTransformer(new Agent());","        Scope.premain(args,jvm);\n        jvm.addTransformer(new Agent());")],
            "Probe.java":[("final String[] keys=","long cycleStart;\n    static final String[] keys=Scope.keys("),
                          ('".split(",");','".split(","));'),
                          ("        cpu=bean.","        cycleStart=Scope.cycles();\n        cpu=bean."),
                          ("        if(n==rows.length) {","        Scope.copy(r);\n        if(n==rows.length) {")]})
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        def altered(paths,root,changes):
            files=enhance(paths,root,changes)
            # factory198 appends PROBE itself
            prev.PROBE=files[-1]
            return files[:-1]+[WATCH]
        original=prev.PROBE
        with patch.object(prev,"PROBE",Path(tmp)/"Probe.java"),patch.object(prev,"modified",altered):
            prev.PROBE.write_bytes(original.read_bytes())
            meta=raw_install(home)
        (home/"sites.txt").write_text("\n".join(sites())+"\n",encoding="ascii",newline="\n")
        vc,sdk=native(Path(tmp))
        (home/"counter.dll").write_bytes((Path(tmp)/"counter.dll").read_bytes())
        meta.update({"counter.dll":lab.digest(home/"counter.dll"),"sites.txt":lab.digest(home/"sites.txt"),
                     "compiler":vc,"sdk":sdk})
        return meta


def run(out,port):
    class Sample(raw_server):
        def __enter__(self):
            self.options+=("-Dscope="+str(self.j[0]!="0").lower(),)
            s=super().__enter__()
            if self.j.startswith("3"):
                s.wait("SCOPE phase 72")
            return s
    sample=prev.sample
    def trial(home,out,j,port):
        Sample.j=j
        with patch.object(prev,"Server",Sample):
            sample(home,out,j,port)
        hooks=re.findall(r"SCOPE hook (\w+)",(home/"trial.log").read_text(encoding="utf8",errors="replace"))
        check(set(hooks)==({"root"} if j[0]=="0" else {x[0] for x in SITES}),"hooks "+str(hooks))
    with patch.multiple(prev,install=install,sample=trial,JOBS=JOBS,sources=sources):
        prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25582)
    args=p.parse_args()
    run(args.output,args.port)
