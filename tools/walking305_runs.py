"""Observe normal pacing and sender opportunities on four reopened servers. No reader patch."""
from pathlib import Path
import argparse
import os
import re
import subprocess
import tempfile
import time
from unittest.mock import patch
import bypass304_runs as previous
import walk293_runs as old
from walk293_runs import lab,build,check,qa_pointer

EXP=lab.ROOT/"experiments/305"
JAVA=EXP/"Footclock.java"
JOBS={"P0":"0BM","P1":"1BM","L0":"8BM","L1":"9BM"}
original_sources=old.sources
original_trial=old.trial
original_confirm=old.confirm


def sources():
    return original_sources()|previous.sources()|{f.relative_to(lab.ROOT).as_posix():lab.digest(f)
           for f in (Path(__file__),JAVA,EXP/"Plan.md")}


def agent(work):
    jar=work/"walk.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        code=old.JAVA.read_text(encoding="utf8")
        for a,b in [
            ("path=Path.of(arg);",'if("clock".equals(arg)){Footclock.premain(arg,vm);return;}path=Path.of(arg);'),
            ("input,use","input,use,epoch"), ('+","+result);','+","+result+","+System.currentTimeMillis());')]:
            check(code.count(a)==1,"client method")
            code=code.replace(a,b)
        target=Path(tmp)/"Walk.java"
        target.write_text(code,encoding="utf8")
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",build.EXPORT,
                        "-d",tmp,target,JAVA],check=True)
        build.jar(jar,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.walk.Walk\r\n\r\n"})
    return jar


def trial(home,source,port,args,key,out,records,jar):
    class Live(old.q.Live):
        def __enter__(self):
            params=subprocess.list2cmdline(["--add-exports="+build.EXPORT,"-javaagent:"+str(jar)+"=clock"])
            with patch.dict(os.environ,JDK_JAVA_OPTIONS=params):
                return super().__enter__()
    times=["site,start,end"]
    def confirm(s,i,expected):
        begin=time.time_ns()//1000000
        original_confirm(s,i,expected)
        times.append(f"{i},{begin},{time.time_ns()//1000000}")
    with patch.object(old.q,"Live",Live),patch.object(old,"confirm",confirm):
        info=original_trial(home,source,port,args,key,out,records,jar)
    sites=sorted(re.findall(r"FOOT site (\d+)",(home/"return.log").read_text(encoding="utf8",errors="replace")))
    check(sites==list("012345"+"6"*9),"interval sites "+str(sites))
    (out/f"{key}-marks.csv").write_text("\n".join(times)+"\n",encoding="ascii",newline="\n")
    (out/f"{key}-time.csv").write_text((home/"footclock.csv").read_text(),encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):parser.add_argument(arg,type=Path)
    parser.add_argument("--port",type=int,default=25305)
    parser.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    qa_pointer.agent()
    with patch.object(old,"JOBS",JOBS),patch.object(old,"sources",sources),patch.object(
            old,"agent",agent),patch.object(old,"trial",trial):
        old.run(parser.parse_args())
