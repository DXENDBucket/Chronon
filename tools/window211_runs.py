"""Require the same ordered terminal results across a bounded writer and a genuinely opaque one."""
from pathlib import Path
import argparse
from unittest.mock import patch
import joint204_runs as j
import range208_runs as a

EXP=j.lab.ROOT/"experiments/211"
BODY=EXP/"Window.java.in"
JOBS=a.JOBS


def sources():
    return j.sources()|a.sources()|{p.relative_to(j.lab.ROOT).as_posix():j.lab.digest(p) for p in (BODY,Path(__file__))}


def adapted(folder):
    files=j.adapted(folder)
    original,=[p for p in files if p.name=="Trial.java"]
    src=original.read_text(encoding="utf8")
    before=src[src.index("    private void note("):src.index("    void finish(")]
    code="""    private void note(int i,int delta) {
        Ledger.require(delta==1);
        inv.produced(i);
        if(valid[i]) stock[i]++;
    }

"""+BODY.read_text(encoding="utf8").rstrip()+"\n\n"
    return j.base.modified(files+a.JAVA,folder,{
        "Trial.java":[("implements chronon.fuse.Plan.Source","implements chronon.fuse.Invalidation.Host"),
                      (before,code)],
        "Agent.java":[("rebuilds,proof\\n","rebuilds,proof,pages,touched,rereads,revokes\\n"),
                      ('System.getProperty("joint","J").charAt(0)','e.trial.strategy211.charAt(0)'),
                      ("append(e.trial.proof).append('\\n');","""append(e.trial.proof).append(',')
            .append(e.trial.inv.pages).append(',').append(e.trial.inv.touched).append(',')
            .append(e.trial.inv.rereads).append(',').append(e.trial.inv.revokes).append('\\n');""")]})


def run(out,port):
    linked=j.build.install
    def install(home):
        server=linked(home)
        jars=j.fuse.modules(home/"fuse",home/"chronon.jar")
        return server|{"fuse/"+k:v for k,v in jars.items()}
    data=sources()
    def sample(home,out,jid,port):
        server=j.prev.qa.Server
        def arm(*args):
            return server(*args,"-Drange211="+jid[-1])
        with patch.object(j.prev.qa,"Server",arm):
            j.old.sample(home,out,jid[:-1]+"N",port)
        for ext in (".bin",".dat",".csv.gz",".txt","-gc.txt"):
            (out/(jid[:-1]+"N"+ext)).rename(out/(jid+ext))
    with j.tempfile.TemporaryDirectory(dir=j.lab.WORK) as tmp:
        with patch.multiple(j.build,JAVA=adapted(Path(tmp)),install=install),patch.multiple(
                j.prev,JOBS=JOBS,sample=sample,sources=lambda:data):
            j.prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
