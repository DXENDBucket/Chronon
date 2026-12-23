"""Reopen the first 319 pair with the normal depot and a passive task trace."""
import argparse,gzip,os,subprocess,tempfile
from pathlib import Path
from unittest.mock import patch
import walk317_runs as prev
import retry319_runs as trial
from walk317_runs import lab,old,qa_pointer,JOBS
from admission318_runs import JAVA as QUEUE

EXP=lab.ROOT/"experiments/320"
JAVA=EXP/"WalkTrace.java"
BASE=old.trial

def sources():
    return prev.sources()|trial.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),JAVA,EXP/"Plan.md")}

def observe(home,source,port,args,key,out,records,jar):
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",old.build.EXPORT,
                        "-d",tmp,QUEUE,JAVA],check=True)
        agent=home/"observe.jar"
        old.build.jar(agent,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.WalkTrace\r\n\r\n"})
    class Observed(old.q.Live):
        def __enter__(self):
            # The controller only passes this variable to its child server. Restore before clients.
            with patch.dict(os.environ,JDK_JAVA_OPTIONS="-javaagent:observe.jar"):
                return super().__enter__()
    with patch.object(old.q,"Live",Observed):
        info=BASE(home,source,port,args,key,out,records,jar)
    (out/f"{key}-queue.csv.gz").write_bytes(gzip.compress((home/"walk-queue.csv").read_bytes(),mtime=0))
    (out/f"{key}-observe.txt").write_text(lab.digest(agent),encoding="ascii")
    return info

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("output","cache","minecraft","client","version","input"):parser.add_argument(arg,type=Path)
    parser.add_argument("--port",type=int,default=25320)
    parser.add_argument("--jobs",nargs="+",choices=JOBS,default=list(JOBS))
    qa_pointer.agent()
    with patch.object(old,"JOBS",JOBS),patch.object(old,"sources",sources),patch.object(
            old,"confirm",prev.confirm),patch.object(old,"mask",lambda data:prev.mask(data,prev.SLOTS)),patch.object(
            old,"trial",observe):
        old.run(parser.parse_args())
