"""Paired original and optimized production with identical clocks and no resource sampling."""
import argparse
import hashlib
from pathlib import Path
from unittest.mock import patch

import sampler91_runs as prior
from sampler91_runs import d,ref,lab,h,check,f,s,SIZES,ORDER
from marathon90_runs import plan,annotated

EXP=lab.ROOT/"experiments/92"
JOBS=[f"{i}A92{arm}" for i,pair in enumerate(ORDER) for arm in pair]
original=d.bench


def sources():
    return prior.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench(arm):
    code=original(arm)
    check(code.count("Pressure59.")==3,"probe")
    return code.replace("Pressure59.","Switch91.")


def hashes():
    return prior.hashes() | {k:hashlib.sha256(bench(k).encode()).hexdigest() for k in "PC"}


def build(tmp,a,arm):
    jar=ref.jar

    def include(folder,mod,java,mixins):
        return jar(folder,mod,[*java,prior.JAVA],mixins)

    with patch.object(ref,"jar",include),patch.object(d,"bench",bench):
        return d.build(tmp,a,arm)


def run(out):
    # Both arms use the identical "full" plan. Only "read" enables Pressure59.
    check(all(phase[0]=="full" for j in JOBS for phase in plan(j)),"plan")
    with patch.multiple(f,SIZES=SIZES,JOBS=JOBS,plan=plan,annotated=annotated,
                        build=build,sources=sources,hashes=hashes):
        f.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
