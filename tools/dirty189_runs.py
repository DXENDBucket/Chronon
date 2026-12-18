"""Stress read barriers on the same eight contiguous 128-tick laboratory phases."""
import argparse
from pathlib import Path
import tempfile
from unittest.mock import patch

import direct186_runs as direct
from direct186_runs import lab,build,check,prev

EXP=lab.ROOT/"experiments/189"
TRIAL=EXP/"Trial.java"
JOBS=[str(i)+arm for i,row in enumerate(("RSDI","SIRD","IDSR","DRIS")) for arm in row]


def sources():
    return direct.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (TRIAL,Path(__file__))}


def adapted(folder):
    changes={
      "Adapter.java":[("    int units(","""    void relay(Port source, Port sink) {
        Object left=object(source.out),right=object(sink.out);
        Ledger.require(allowed(left) && allowed(right) && left!=right);
        int a=count(left,0,stone),b=count(right,0,stone);
        Ledger.require(a>=1 && a<=64 && b>=0 && b<64);
        change(source.out,left,0,stone,a-1);
        change(sink.out,right,0,stone,b+1);
    }
    int units(""")],
      "Engine.java":[("trial.stones[i]++;","trial.delivered(i);")],
      "Agent.java":[("answer,view_ns\\n","answer,view_ns,move_ns,edits,intermediate\\n"),
         ("append(e.trial.viewNs).append('\\n');","""append(e.trial.viewNs)
            .append(',').append(e.trial.moveNs).append(',').append(e.trial.edits)
            .append(',').append(e.trial.intermediate).append('\\n');""")]}
    paths=[TRIAL]
    for f in direct.adapted(folder):
        if f.name=="Trial.java": continue
        if f.name not in changes:
            paths.append(f)
            continue
        text=f.read_text(encoding="utf8")
        for old,new in changes[f.name]:
            check(text.count(old)==1,"source anchor")
            text=text.replace(old,new)
        dst=folder/f.name
        dst.write_text(text,encoding="utf8",newline="\n")
        paths.append(dst)
    return paths


def sample(home,out,j,port):
    server=prev.qa.Server
    def arm(*args):
        return server(*args,"-Dchronon.viewer="+j[-1])
    with patch.object(prev.qa,"Server",arm):
        direct.base.sample(home,out,j,port)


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
