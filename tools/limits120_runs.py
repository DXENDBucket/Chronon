"""Matched inventory populations, alternating the first available slot and ownership hints."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import reach112_runs as common
import reload118_runs as hint
from reach112_runs import lab,ref,check,base,h

EXP=lab.ROOT/"experiments/120"
ORDERS=(("lateP","lateC","frontC","frontP"),
        ("frontP","frontC","lateC","lateP"),
        ("lateC","lateP","frontP","frontC"))
JOBS=[f"{i}A120{k}" for i,order in enumerate(ORDERS) for k in order]


def sources():
    return hint.sources() | common.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def plan(j):
    return [(j[5:],61440,121,521)]


def bench(arm):
    return ref.replace(common.original("C"),[
        ("long approval=", """Prefix118.enabled=phase.name.endsWith("C");
        int hole=phase.name.startsWith("late")?23:0;
        for (int i=0;i<live;i++) for (int j=0;j<24;j++) if (j!=hole) {
            Prefix118.put(out[i],j,new ItemStack(Items.STONE,64));
        }
        long approval="""),
        ("Term95.turns=0;","Term95.turns=0; Prefix118.reset();"),
        ("reused\\n","reused,prefix,slots\\n"),
        ("Era105.Stats.reads}","Era105.Stats.reads,Prefix118.reads,Prefix118.skips}"),
        ("selected(i) && slot==0","selected(i) && slot<24"),
        ("if (selected(i)) out[i].setItem(0,ItemStack.EMPTY);","")])


def hashes():
    return base.hashes() | {"experiment":hashlib.sha256(bench("C").encode()).hexdigest(),
                            "tracker":hashlib.sha256(hint.tracked().encode()).hexdigest()}


def annotated(rows,j):
    name=plan(j)[0][0]
    check(all(r["phase"]==name for r in rows),"plan")
    for r in base.annotated([dict(r,phase="full") for r in rows],j[:-1]+"C"):
        reads=2*r["made"] if name=="lateC" else 0
        check(r["prefix"]==reads and r["slots"]==23*reads,"skips "+str(r["step"]))
        yield dict(r,phase=name)


def shared(tmp,a):
    with hint.include(),patch.object(base,"bench",bench):
        jar=base.build(tmp,a,"C")
    return {"P":jar,"C":jar}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    common.collect(parser.parse_args().output,JOBS,plan,sources(),hashes(),shared,annotated)
