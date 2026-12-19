"""Hold-out validation of five distinct masks. Empty sentinel verification stays on."""
import gzip
from pathlib import Path
from unittest.mock import patch

import subset223_runs as prev
from subset223_runs import base,lab,modified

EXP=lab.ROOT/"experiments/224"
CELLS=EXP/"Cells224.java"
# view, simulation, natural spawning enabled
PLAN={"0VN":(8,5,False),"1VN":(7,9,False),"0VF":(8,5,False),"2VN":(8,5,True)}
JOBS=list(PLAN)


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (CELLS,Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Loop.java":[("Subset223.step(index);","Subset223.step(index);\n        Cells224.step(index);")],
        "Cover.java":[("if(Thread.currentThread()==main && active) values[id]++;",
                       "if(Thread.currentThread()==main && active) { values[id]++; Cells224.mark(id); }"),
                      ("        // Fingerprints only.","        Cells224.position(key);\n        // Fingerprints only.")]}),
        CELLS]


def sample(home,out,j,port,args):
    view,sim,mobs=PLAN[j]
    raw=base.g.qa.runtime
    def runtime(folder):
        live=raw(folder)
        configure=live.properties
        def configure_world(where,p):
            configure(where,p)
            if mobs:
                props=where/"server.properties"
                text=props.read_text(encoding="ascii")
                for key in ("spawn-monsters","spawn-animals"):
                    base.check(text.count(key+"=false")==1,"spawn property")
                    text=text.replace(key+"=false",key+"=true")
                base.check(text.count("difficulty=peaceful")==1,"difficulty")
                props.write_text(text.replace("difficulty=peaceful","difficulty=normal"),encoding="ascii",newline="\n")
        live.properties=configure_world
        return live
    with patch.object(base,"distances",lambda _: (view,sim)),patch.object(base.g.qa,"runtime",runtime):
        info=prev.sample(home,out,j,port,args)
    # Check the actual resulting profile. Do not archive machine-specific properties.
    keys=("difficulty","view-distance","simulation-distance","spawn-monsters","spawn-animals")
    actual=[line for line in (home/"server.properties").read_text(encoding="ascii").splitlines()
            if line.partition("=")[0] in keys]
    (out/(j+"-profile.txt")).write_text("\n".join(sorted(actual))+"\n",encoding="ascii",newline="\n")
    (out/(j+"-cells.bin.gz")).write_bytes(gzip.compress((home/"cells.bin").read_bytes(),mtime=0))
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
