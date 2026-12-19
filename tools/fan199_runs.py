"""Keep one reversible physical transfer between the first three reads, increase observers."""
from pathlib import Path
import argparse
import tempfile
from unittest.mock import patch

import island196_runs as parent
from island196_runs import lab,prev,build,base,sample

EXP=lab.ROOT/"experiments/199"
FANS=(1,64,1024,2048,4096,6144,8192,8192)
MOVES=(0,1,1,1,1,1,1,1)
JOBS=["0N","1N","2N"]


def sources():
    return parent.sources()|{"tools/fan199_runs.py":lab.digest(Path(__file__))}


def adapted(folder):
    return base.modified(parent.adapted(folder),folder,{"Trial.java":[
        ("{1,32,64,3,3,3,3,3}","{"+",".join(map(str,FANS))+"}"),
        ("{0,0,0,1,256,256,4096,1}","{"+",".join(map(str,MOVES))+"}"),
        ("PAIRS[scene]!=0 && viewer>0","PAIRS[scene]!=0 && viewer>0 && viewer<=2")]})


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
