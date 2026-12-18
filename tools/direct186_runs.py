"""Change just the observer read path of round 185. Compile calls to the pinned server directly."""
import argparse
from pathlib import Path
import re
import tempfile
from unittest.mock import patch

import viewers185_runs as base
from viewers185_runs import build,lab,check,prev,JOBS

EXP=lab.ROOT/"experiments/186"
READER=EXP/"Reader.java"
TEMPLATE=EXP/"BarrelReader.java.in"


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),READER,TEMPLATE)}


def generate(template,mappings):
    def name(token):
        identifier=mappings[token[1]]
        check(re.fullmatch("[a-zA-Z_$][a-zA-Z0-9_$]*",identifier),"identifier")
        return identifier
    return re.sub(r"@(\w+)@",name,template)


def adapted(folder):
    paths=base.adapted(folder)
    source=folder/"BarrelReader.java"
    mappings=dict(line.split("=",1) for line in build.names().decode("ascii").splitlines())
    source.write_text(generate(TEMPLATE.read_text(encoding="utf8"),mappings),encoding="utf8",newline="\n")
    adapter=folder/"Adapter.java"
    code=adapter.read_text(encoding="utf8")
    start=code.index("    int units(")
    end=code.index("    void checkStock(",start)
    code=code[:start]+"""    private final Reader direct=Reader.create();
    int units(Port p) {
        int total=direct.units(level,p.out,stone);
        reads+=27;
        return total;
    }
"""+code[end:]
    adapter.write_text(code,encoding="utf8",newline="\n")
    return [*paths,READER,source]


def run(out,port):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        manifest=sources()
        with patch.object(build,"JAVA",adapted(Path(tmp))),patch.multiple(
                prev,JOBS=JOBS,sample=base.sample,sources=lambda:manifest):
            prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
