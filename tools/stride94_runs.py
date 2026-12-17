"""Rotate sparse nested clocks across a loaded production layout. Control has no added hooks."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import off92_runs as old
from off92_runs import lab,ref,h,check,f,SIZES,plan
from drain89_runs import costs

EXP=lab.ROOT/"experiments/94"
JOBS=[f"{i}A94{a}" for i,pair in enumerate(("PC","CP","PC")) for a in pair]
JAVA=[EXP/"Clock94.java",EXP/"Stride94.java"]
KEYS="m_ns,h_ns,push_ns,pull_ns,msites,hsites,pushed,pulled,clock_ns"


def sources():
    return old.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),*JAVA)}


def bench(arm):
    code=old.bench("C")
    if arm=="P":
        return code
    return ref.replace(code,[
        ("Flow83.reset();","Flow83.reset(); Stride94.reset(step);"),
        ("pipe,raw\\n",f"pipe,raw,{KEYS}\\n"),
        ("log.append('\\n');","for (long v:Stride94.totals) log.append(',').append(v); log.append('\\n');")])


def hashes():
    return old.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


def build(tmp,a,arm):
    jar=ref.jar

    def include(folder,mod,java,mixins):
        if arm=="C":
            java=[*java,*JAVA]
            mixins=[*mixins,"Press94","Pipe94"]
        return jar(folder,mod,[*java,old.prior.JAVA],mixins)

    with patch.object(ref,"jar",include):
        return old.d.x.tuned(tmp/("stride"+arm),a,bench(arm),False,True)


def sites(k,n=61440):
    # Independent count over all vertical layers and x,z. See histogram in report tests.
    return sum(1 for y in range(n//1024) for z in range(32)
               if ((k//8+k%8*19-17*z-13*y)&63)<32)


def annotated(rows,job):
    for r in old.annotated(rows,job[:-1]+"C"):
        if job[-1]=="C":
            k=r["step"]
            count=sites(k)
            check(r["msites"]==r["hsites"]==count and
                  r["pushed"]==count*int(8<=k<=512 and k%8==0) and
                  r["pulled"]==count*int(k<512 and k%8==0),"stride")
            check(0<r["clock_ns"] and r["m_ns"]>0 and r["h_ns"]>=r["push_ns"]+r["pull_ns"]>=0,"nest")
        else:
            check("msites" not in r,"probe")
        yield r


def run(out):
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes,costs=costs):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
