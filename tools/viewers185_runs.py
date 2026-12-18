"""Same ordered consumer invocations. Cache a scalar for the duration of a provably pure interval only."""
import argparse
import gzip
from pathlib import Path
import re
import tempfile
from unittest.mock import patch

import observe182_runs as prev
from observe182_runs import lab,build,qa,check

EXP=lab.ROOT/"experiments/185"
TRIAL=EXP/"Trial.java"
JOBS=[str(i)+a for i,order in enumerate(("RS","SR","RS")) for a in order]


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (TRIAL,Path(__file__))}


def adapted(folder):
    paths=[TRIAL]
    changes={
      "Adapter.java":[("    void checkStock(", """    int units(Port p) {
        Object box=object(p.out);
        Ledger.require(allowed(box) && box.getClass()==barrel);
        int total=0;
        for(int i=0;i<27;i++) {
            int n=count(box,i,stone);
            Ledger.require(n>=0 && n<=64);
            total+=n;
        }
        return total;
    }
    void checkStock(""")],
      "Agent.java":[("delivered,work,records\\n","delivered,work,records,subscribers,queries,answer,view_ns\\n"),
                    ("        engine.tick();","        engine.tick();\n        if (capture && engine.step>0) engine.trial.inspect(engine);"),
                    ("append(b.records()).append('\\n');","""append(b.records()).append(',')
           .append(e.trial.subscribers).append(',').append(e.trial.queries).append(',')
           .append(e.trial.answer).append(',').append(e.trial.viewNs).append('\\n');""")]}
    for file in build.JAVA:
        if file.name=="Trial.java": continue
        if file.name not in changes:
            paths.append(file)
            continue
        text=file.read_text(encoding="utf8")
        for old,new in changes[file.name]:
            check(text.count(old)==1,"anchor")
            text=text.replace(old,new)
        dst=folder/file.name
        dst.write_text(text,encoding="utf8",newline="\n")
        paths.append(dst)
    return paths


def sample(home,out,j,port):
    opts=["-Dchronon.capture=true","-Dchronon.qa.trial=true","-Dchronon.scan=true",
          "-Xlog:gc:file=trial-gc.log:uptimenanos,tags"]
    if j[-1]=="S": opts.append("-Dchronon.share=true")
    with qa.Server(home,port,"trial",*opts) as s:
        s.sync("tick sprint 1100t","chronon trial")
        s.wait("LIVE complete ",timeout=420)
        s.wait("Sprint completed",timeout=30)
        s.sync("save-all flush")
    log=s.read()
    check("joined the game" not in log and "left the game" not in log,"players")
    clean=re.findall(r"(?:LIVE (?:ready |complete |module=|tickHook=)|Sprint completed|All dimensions are saved)[^\r\n]*",log)
    (out/(j+".txt")).write_text("\n".join(clean)+"\n",encoding="ascii",newline="\n")
    (out/(j+".csv.gz")).write_bytes(gzip.compress((home/"live.csv").read_bytes(),mtime=0))
    (out/(j+"-gc.txt")).write_text((home/"trial-gc.log").read_text(),encoding="ascii",newline="\n")
    build.legacy.shared.snapshot(home/"world",out,j)


def run(out,port):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        manifest=sources()
        with patch.object(build,"JAVA",adapted(Path(tmp))),patch.multiple(
                prev,JOBS=JOBS,sample=sample,sources=lambda:manifest):
            prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
