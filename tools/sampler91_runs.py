"""Toggle only Pressure59 on the same optimized server. Observe the entire inter-tick gap."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import marathon90_runs as d
from marathon90_runs import lab,ref,check,h,s,f,SIZES

EXP=lab.ROOT/"experiments/91"
JAVA=EXP/"Switch91.java"
ORDER=("PC","CP","CP","PC")
JOBS=[f"{i}A91{arm}" for i,pair in enumerate(ORDER) for arm in pair]
NAME={"P":"read","C":"idle"}


def plan(job):
    return [(NAME[job[-1]],SIZES[0],121,d.STEPS)]


def sources():
    return d.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (Path(__file__),JAVA)}


def bench():
    code=d.bench("C")
    check(code.count("Pressure59.")==3,"sampler invocation count")
    return code.replace("Pressure59.","Switch91.")


def hashes():
    return d.hashes() | {"shared":hashlib.sha256(bench().encode()).hexdigest()}


def annotated(rows,job):
    check(all(row["phase"]==NAME[job[-1]] for row in rows),"sampler mode")
    common=[dict(row,phase="full") for row in rows]
    yield from d.annotated(common,job[:-1]+"C")


def run(out):
    build_jar=ref.jar
    probe=None

    def build(tmp,a,arm):
        nonlocal probe
        if probe is None:
            def include(folder,mod,java,mixins):
                return build_jar(folder,mod,[*java,JAVA],mixins)
            with patch.object(ref,"jar",include):
                probe=d.x.tuned(tmp/"shared",a,bench(),d.PULL,d.STATIC)
        return probe

    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes,costs=d.x.costs):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
