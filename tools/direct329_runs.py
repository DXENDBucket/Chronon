"""Three alternating pairs, both on the stock unload path, without the queue identity or clock probes."""
from pathlib import Path
import sys
import service328_runs as d
from service328_runs import base,lab,instrument,run

EXP=lab.ROOT/"experiments/329"
JOBS=d.diag.prior.prior.JOBS
TRACE=False

def sources():
    return d.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),EXP/"Plan.md")}

def sample(home,out,j,port,args):
    return d.sample(home,out,j,port,args,False)

if __name__=="__main__":run(sys.modules[__name__])
