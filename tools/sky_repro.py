"""Recheck the outdoor-barrel reference mismatch on a disposable server, RAW only."""
import argparse
from pathlib import Path
import tempfile
import zipfile

from fixed_saves import instance
import natural_saves as ns


def reproduce(dest):
    ns.t.runtime()
    with tempfile.TemporaryDirectory(dir=ns.lab.WORK) as folder:
        base=Path(folder)
        old=ns.SOURCES[0]
        code=old.read_text(encoding="utf8")
        edits=[("+6,-64,","+6,200,"),
               ("!level.getBlockState(p).is(Blocks.BEDROCK)","!level.isEmptyBlock(p)")]
        for a,b in edits:
            if code.count(a)!=1:
                raise ValueError("fixture drift")
            code=code.replace(a,b)
        variant=base/old.name
        variant.write_text(code,encoding="utf8",newline="\n")
        ns.SOURCES[0]=variant
        try:
            probe,_=ns.build(base)
        finally:
            ns.SOURCES[0]=old
        work=base/"instance"
        instance(work,probe)
        with zipfile.ZipFile(ns.SNAP) as z:
            z.extractall(work)
        try:
            ns.launch(work,0,18,"RAW")
        except RuntimeError as err:
            log=Path(err.args[0]).read_text(encoding="utf8",errors="replace")
            if "java.lang.AssertionError: submitted NBT" not in log:
                raise
            lines=[r for r in log.splitlines() if r.startswith(("MEASURED_18","difference ","java.lang.AssertionError:"))]
        else:
            lines=["No mismatch in this run"]
        dest.parent.mkdir(parents=True,exist_ok=True)
        with dest.open("x",encoding="utf8",newline="\n") as stream:
            stream.write("\n".join(lines)+"\n")
        print(*lines,sep="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    reproduce(p.parse_args().output)
