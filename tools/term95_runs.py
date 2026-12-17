"""Bind a complete real ticker list and invoke both host methods in validated order."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import off92_runs as old
from off92_runs import lab,ref,h,check,f,SIZES,plan
from drain89_runs import costs

EXP=lab.ROOT/"experiments/95"
JOBS=[f"{i}A95{a}" for i,pair in enumerate(("CP","PC","CP")) for a in pair]
JAVA=[EXP/"Term95.java",EXP/"Dispatch95.java",EXP/"Turn95.java"]
HOOKS=["Dispatch95","Machine95"]


def sources():
    return old.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),*JAVA)}


def bench(arm):
    code=old.bench("C")
    if arm=="P":
        return code
    return ref.replace(code,[
        ("Flow83.reset();","Flow83.reset(); Term95.turns=0;"),
        ('long approval=', 'Term95.attach(level,live); long approval='),
        ("pipe,raw\\n","pipe,raw,turns\\n"),
        ("Flow83.pushed,Flow83.pulled}", "Flow83.pushed,Flow83.pulled,Term95.turns}")])


def hashes():
    return old.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


def build(tmp,a,arm):
    jar=ref.jar

    def include(folder,mod,java,mixins):
        if arm=="C":
            java=[*java,*JAVA]
            mixins=[*mixins,*HOOKS]
        return jar(folder,mod,[*java,old.prior.JAVA],mixins)

    with patch.object(ref,"jar",include):
        return old.d.x.tuned(tmp/("term"+arm),a,bench(arm),False,True)


def annotated(rows,job):
    for r in old.annotated(rows,job[:-1]+"C"):
        if job[-1]=="C":
            check(r["turns"]==2*r["size"],"unbound "+str(r["step"]))
        else:
            check("turns" not in r,"control")
        yield r


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes,costs=costs):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
