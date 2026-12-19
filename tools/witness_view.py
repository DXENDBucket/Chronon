"""Pack distinct observed 5-bit grids for the portable, per-tick experiment 225 viewer."""
import gzip
import json
from pathlib import Path

import cross225_report as report
from cover219_report import read

ROOT=Path(__file__).resolve().parents[1]
PAGE=ROOT/"docs/witness.html"


def data(path):
    # Lossless dictionary, including every transition and all empty positions.
    unique={}
    scenes={}
    for job,points in report.d.PATHS.items():
        frames=gzip.decompress((path/(job+"-cells.bin.gz")).read_bytes())
        rows=read(path/(job+"-cover.csv.gz"))
        sequence=[unique.setdefault(obs,len(unique)) for obs,_ in report.validated(frames,rows)]
        scenes[job]={"indices":sequence,"targets":[report.LABEL[p] for p in points]}
    return dict(scenes=scenes,grids=[s.hex() for s in unique],
                positions={name:p for p,name in report.LABEL.items()},
                models={k:[m.hex() for m in pair] for k,pair in report.MODELS.items()})


def render(path=ROOT/"experiments/225/runs"):
    page=Path(__file__).with_name("witness.in.html").read_text(encoding="utf8")
    return page.replace("__DATA__",json.dumps(data(path),separators=(",",":"))).encode("utf8")


if __name__=="__main__":
    PAGE.write_bytes(render())
