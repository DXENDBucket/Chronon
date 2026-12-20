"""Complete loop A/B for the post-graph exact-distance cache, with a common position bridge."""
from pathlib import Path
import re
import shutil
import tempfile
from unittest.mock import patch

import near230_runs as near
from near230_runs import base,lab,modified,check

EXP=lab.ROOT/"experiments/232"
CURSOR=EXP/"Cursor232.java"
JOBS="0BU 0AU 1AU 1BU 2BU 2AU 0AE 0BE 0BO 0AO 0AF 0BF".split()


def sources():
    inputs=(Path(__file__),Path(near.__file__),near.NEAR,CURSOR,EXP/"Plan.md")
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in inputs}


def fixed(paths,root):
    # Both arms retain all world reads. Only reuse the immutable input if all
    # three components still match the requested position. Never retain blocks.
    return [*modified(paths,root,{
        "Engine.java":[("        long start=System.nanoTime();\n        trunks.scan(layout,game);",
                         """        Cursor232.ordinal=0;
        long start=System.nanoTime();
        trunks.scan(layout,game);""")],
        "MappedAccess.java":[("    public boolean cable(","""    private final jd[] coordinates232=new jd[32768];
    public boolean cable("""),
                             ("var p=new jd(x,y,z);","""int i=chronon.live.Cursor232.ordinal++;
        jd p=i<coordinates232.length?coordinates232[i]:null;
        if(p==null || p.u()!=x || p.v()!=y || p.w()!=z) {
            p=new jd(x,y,z);
            if(i<coordinates232.length) coordinates232[i]=p;
            chronon.live.Cursor232.misses++;
        }""")]}),CURSOR]


def instrument(paths,root):
    files=near.inject(base.instrument(paths,root),root)
    # Reuse the exact attachment points, but no Cover transformer or counters.
    files=modified([p for p in files if p!=base.COVER],root,{
        "Agent.java":[("Cover.premain(jvm);",'System.out.println("CABLE232 near "+System.getProperty("near230","off"));')],
        "Loop.java":[("Cover.step(index);","Cursor232.step(index);")]})
    return fixed(files,root)


def mode(j):
    check(j in JOBS,"unknown job")
    return "live" if j[1]=="A" else "off"


def capture(home):
    cfg=(home/"server.properties").read_text(encoding="ascii").splitlines()
    keys=("view-distance","simulation-distance","difficulty","spawn-monsters","spawn-animals")
    profile=sorted(line for line in cfg if line.partition("=")[0] in keys)
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    hooks=sorted(re.findall(r"(?:NEAR |CABLE232 |COVER site |HOT227 |SCAN220 |SUBSET223 |WITNESS )[^\r\n]*",log))
    check(not any((home/name).exists() for name in ("cover.csv","near230.csv","hot227.csv",
                                                   "scan220.csv","subset223.csv","witness226.csv")),"probes")
    return profile+hooks


def sample(home,out,j,port,args):
    class Trial(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dnear230="+mode(j))

    # 214 drives O requests and the sprint. 219 places the actual player(s),
    # including the second teleport and settle time in F.
    key=j[:-1]+"S" if j.endswith("E") else j
    with patch.object(base.b,"Server",Trial),patch.object(
            base.online,"attach",lambda *params:base.attach(*params,a=j[-1])):
        with tempfile.TemporaryDirectory(dir=home) as tmp:
            info=base.SAMPLE(home,Path(tmp),key,port,args)
            for f in Path(tmp).iterdir():
                check(f.name.startswith(key),"run prefix")
                shutil.copyfile(f,out/(j+f.name[len(key):]))
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    sites=re.findall(r"(?:COVER site |MOVE gate )[^\r\n]+",log)
    (out/(j+"-sites.txt")).write_text("".join(line+"\n" for line in sites),encoding="ascii",newline="\n")
    (out/(j+"-profile.txt")).write_text("\n".join(capture(home))+"\n",encoding="ascii",newline="\n")
    return info


def verify(out,j):
    from steady232_report import one
    one(out,j)


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample,verify)
