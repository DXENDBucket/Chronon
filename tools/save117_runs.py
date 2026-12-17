"""Compare the two genuine cold starts against an uninterrupted process, retaining original ranks."""
import refill116_report as source
from refill116_report import check,state

EXP=source.d.lab.ROOT/"experiments/117"


def load():
    root=source.d.EXP
    data=source.read(root)
    candidates=source.d.JOBS[1:]
    live,p,c=[data[j] for j in candidates]
    disk=source.unpack(root/"runs",candidates[0])
    source.verify(live,disk)
    for rows in (p,c):
        check(all(state(r)==state(disk[i]) for i,r in enumerate(rows[:1024])),"load state")
    return dict(live=live[13*1024:],host=p,direct=c)


def compare(a,b):
    return dict(state=int(state(a)!=state(b)),ranks=int((a["before"],a["after"])!=(b["before"],b["after"])),
          contents=int((a["entering"],a["leaving"])!=(b["entering"],b["leaving"])),
          order=int((a["press"],a["pipe"])!=(b["press"],b["pipe"])),
          commit=int(bool(a["after"])!=bool(b["after"])))


from unittest.mock import patch
from pathlib import Path
import argparse

JOBS=["0A117P","0A117C","1A117aP","1A117aC","1A117bC","1A117bP","1A117cP","1A117cC"]
prior=source.d.sources


def sources():
    lab=source.d.lab
    return prior() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bind():
    return patch.multiple(source.d,JOBS=JOBS,sources=sources)


def repeat(root):
    with bind():
        data=source.read(root)
        for j in JOBS[:2]:
            source.verify(data[j],source.unpack(root/"runs",j))
    return data


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    with bind():
        source.d.run(p.parse_args().output)
