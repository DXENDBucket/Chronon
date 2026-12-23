"""Three balanced pairs on the stock future chain without the #322 identity probes."""
import sys
from pathlib import Path
import lease322_runs as diag
from lease322_runs import base,lab,instrument,run
EXP=lab.ROOT/"experiments/323"
JOBS=diag.prior.prior.JOBS
TRACE=False

def sources():
    return diag.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),EXP/"Plan.md")}

def sample(home,out,j,port,args):
    return diag.sample(home,out,j,port,args,False)

if __name__=="__main__":run(sys.modules[__name__])
