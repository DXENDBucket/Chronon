"""Run the entire 24-stack experiment, retaining each of the sixteen final Anvil records."""
import argparse
import json
import tempfile
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cargo133_runs as cargo
import entity_nbt as nbt
from cargo133_runs import lab,bench,build,check

EXP=lab.ROOT/"experiments/135"
JOBS={f"0A135{k}":(61440,24,5) for k in "PC"}
SLOTS=[z*32+x for z in range(4) for x in range(4)]


def sources():
    return cargo.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),Path(nbt.__file__))}


def run(out):
    base=cargo.direct.base
    execute=base.execute
    dest=out.parent/"final"
    dest.mkdir(parents=True,exist_ok=False)
    def capture(tmp,source,a,probe,job,config,folder):
        @contextmanager
        def freeze(**kwargs):
            with tempfile.TemporaryDirectory(**kwargs) as path:
                yield path
                # This is a full shutdown save. It is never evidence of an earlier durable checkpoint.
                cells=nbt.region((Path(path)/"world/region/r.0.0.mca").read_bytes())
                for i in SLOTS:
                    (dest/f"{job}-{i}.bin").write_bytes(cells[i])
        with patch.object(base,"tempfile",SimpleNamespace(TemporaryDirectory=freeze)):
            return execute(tmp,source,a,probe,job,config,folder)
    with patch.object(base,"execute",capture):
        cargo.collect(out,JOBS,sources)
    manifest=out/"manifest.json"
    data=json.loads(manifest.read_text())
    data["final"]=lab.manifest(dest)
    check(len(data["final"])==len(JOBS)*16,"regions")
    manifest.write_text(json.dumps(data,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
