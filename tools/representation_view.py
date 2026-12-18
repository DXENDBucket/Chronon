"""Build a local viewer for matched real ticks, with an independently computed lane projection."""
import json
from pathlib import Path

import cohort178_report as r

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/representation.html"


def dataset():
    results={}
    path=r.d.EXP/"runs"
    for j in r.d.JOBS:
        if j[-1] not in "PR": continue
        _,live=r.load(path,j)
        results[j]=[[x[k]//100 for k in ("wall","host","world","advance","storage")] for x in live]
    return dict(series=results,stock=[r.stock(i) for i in range(1034)])


def render():
    source=Path(__file__).with_suffix(".in").read_text(encoding="utf8")
    if source.count("@@RECORDS@@")!=1: raise ValueError("template")
    return source.replace("@@RECORDS@@",json.dumps(dataset(),separators=(",",":"))).encode()


if __name__=="__main__":
    PAGE.write_bytes(render())
