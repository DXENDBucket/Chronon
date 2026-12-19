"""Link the exact queries, readers and transfer declaration of 201 into the 199 full server."""
import argparse
import tempfile
from pathlib import Path
from unittest.mock import patch
import fan199_runs as old
import fuse201_runs as fuse
from fan199_runs import lab,prev,base,build

EXP=lab.ROOT/"experiments/204"
BODY=EXP/"Observe.java.in"
JOBS=[str(i)+a for i,order in enumerate(("RJD","JDR","DRJ")) for a in order]


def sources():
    return old.sources()|fuse.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (BODY,Path(__file__))}


def adapted(folder):
    files=old.adapted(folder)
    original,=[f for f in files if f.name=="Trial.java"]
    src=original.read_text(encoding="utf8")
    before=src[src.index("    void inspect("):src.index("    void finish(")]
    return base.modified(files+fuse.JAVA,folder,{
        "Trial.java":[("final class Trial {","final class Trial implements chronon.fuse.Plan.Source {"),
            ("        if(valid==null) return;","        plan.changed(i,delta);\n        if(valid==null) return;"),
            (before,BODY.read_text(encoding="utf8").rstrip()+"\n\n")],
        "Agent.java":[("clear,crc\\n","clear,crc,mode,visits,callbacks,folds,rebuilds,proof\\n"),
            ("append(e.game.crc).append('\\n');","""append(e.game.crc).append(',')
            .append((int)System.getProperty("joint","J").charAt(0)).append(',')
            .append(e.trial.plan.visits).append(',').append(e.trial.plan.callbacks).append(',')
            .append(e.trial.plan.folds).append(',').append(e.trial.plan.refreshes).append(',')
            .append(e.trial.proof).append('\\n');""")]})


def sample(home,out,j,port):
    server=prev.qa.Server
    def arm(*args):
        return server(*args,"-Djoint="+j[-1])
    with patch.object(prev.qa,"Server",arm):
        old.sample(home,out,j[:-1]+"N",port)
    for ext in (".bin",".dat",".csv.gz",".txt","-gc.txt"):
        (out/(j[:-1]+"N"+ext)).rename(out/(j+ext))


def run(out,port):
    install=build.install
    def linked(home):
        server=install(home)
        jars=fuse.modules(home/"fuse",home/"chronon.jar")
        return server|{"fuse/"+k:v for k,v in jars.items()}
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        manifest=sources()
        with patch.multiple(build,JAVA=adapted(Path(tmp)),install=linked),patch.multiple(
                prev,JOBS=JOBS,sample=sample,sources=lambda:manifest):
            prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
