"""Repeat the survival acceptance trace through the mapped adapter."""
import argparse
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import buildable194_runs as prior
import loader_direct as direct

EXP=direct.lab.ROOT/"experiments/197"


def sources():
    return prior.sources()|direct.sources()|{"tools/wired197_runs.py":direct.lab.digest(Path(__file__))}


def run(output,minecraft,client,version,port):
    inputs=sources()
    compiled=SimpleNamespace(install=direct.install,base=prior.build.base)
    with patch.object(prior,"sources",lambda:inputs),patch.object(prior,"build",compiled):
        prior.run(output,minecraft,client,version,port,None)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("output","minecraft","client","version"):
        p.add_argument(name,type=Path)
    p.add_argument("--port",type=int,default=25581)
    args=p.parse_args()
    run(args.output,args.minecraft,args.client,args.version,args.port)
