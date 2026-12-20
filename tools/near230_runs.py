"""Verify the actual player predicate and separate spectator eligibility from ticket contribution."""
from pathlib import Path
from unittest.mock import patch
import re
import witness226_runs as prev
from witness226_runs import base,lab,modified,check

EXP=lab.ROOT/"experiments/230"
NEAR=EXP/"Near.java"
JOBS=["0T","1T","2T","3T","4T"]
RULE="spectatorsGenerateChunks"


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (NEAR,EXP/"Plan.md",Path(__file__))}


def inject(files,root):
    # Must run before the witness, which itself reads the same Set for diagnosis.
    return [*modified(files,root,{
        "Agent.java":[("Cover.premain(jvm);","Near.premain(jvm);\n        Cover.premain(jvm);")],
        "Loop.java":[("Cover.step(index);","Near.step(index);\n        Cover.step(index);")]}),NEAR]


def instrument(paths,root):
    return inject(prev.instrument(paths,root),root)


def sample(home,out,j,port,args):
    ref="2T" if j in ("3T","4T") else j
    original=prev.command
    class Rule(base.b.Server):
        def __init__(self,*params):
            super().__init__(*params,"-Dnear230=verify")

        def sync(self,*commands):
            if commands[0].startswith("chronon ship 0 "):
                raise ValueError("unexpected address")
            if commands[0].startswith("chronon ship 512 "):
                setup=[f"gamerule {RULE} false"] if j in ("3T","4T") else []
                if j=="4T": setup+=["forceload add -104 8","forceload query -104 8"]
                super().sync(*setup,f"gamerule {RULE}")
            return super().sync(*commands)

    with patch.dict(prev.PATHS,{j:prev.PATHS[ref]}),patch.object(base.b,"Server",Rule),patch.object(
        prev,"command",lambda i,_:original(i,ref)):
        info=prev.sample(home,out,j,port,args)
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    records=re.findall(r"(?:NEAR |Gamerule spectatorsGenerateChunks |Game rule spectatorsGenerateChunks |"
                       r"Marked chunk \[-7, 0\]|Chunk \[-7, 0\])[^\r\n]*",log)
    check(any(RULE in s for s in records),"gamerule confirmation")
    (out/(j+"-near.txt")).write_text("\n".join(records)+"\n",encoding="ascii",newline="\n")
    base.record(home,out,j,"near230")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
