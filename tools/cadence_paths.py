"""Split the original JFR diagnostic by storage directory without changing its archived sources."""
import argparse
import csv
from pathlib import Path

import cadence_quiet as base
from factor_report import require

original_sources=base.sources
original_build=base.build
REPLACE={
    "target,tick,dirty":"target,tick,dirty,store,bytes",
    "int tick=0,dirty=0;":'int tick=0,dirty=0; String store="-"; long bytes=0;',
    'var base=Path.of(p).getFileName().toString();':'''var filePath=Path.of(p);
                        var base=filePath.getFileName().toString();
                        if (name.equals("jdk.FileWrite")) bytes=e.getLong("bytesWritten");
                        if (base.endsWith(".mca")) {
                            var folder=filePath.getParent().getFileName().toString();
                            store=switch (folder) {
                                case "region","entities","poi" -> folder;
                                default -> "unknown";
                            };
                        }''',
    r'+tick+","+dirty+"\n"':r'+tick+","+dirty+","+store+","+bytes+"\n"',
}


def sources():
    return {**original_sources(),"tools/cadence_paths.py":base.lab.digest(Path(__file__))}


def build(tmp):
    tmp.mkdir()
    java,*other=base.JAVA
    code=java.read_text(encoding="utf8")
    for a,b in REPLACE.items():
        require(code.count(a)==1,"diagnostic source drift")
        code=code.replace(a,b)
    src=tmp/java.name
    src.write_text(code,encoding="utf8",newline="\n")
    return base.world.build(tmp,[src,*other],["Tick18"])


def measured(operation,folder):
    try:
        base.sources=sources
        base.build=build
        return operation(folder)
    finally:
        base.sources=original_sources
        base.build=original_build


def detail(folder):
    calls=measured(lambda path:list(base.barriers(path)),folder)
    with (folder/"quiet.csv").open() as stream:
        rows=list(csv.DictReader(stream))
    starts={int(r["tick"]):int(r["start"]) for r in rows if r["event"]=="chronon.Barrier"}
    events=[r for r in rows if r["event"]=="jdk.FileWrite" and r["target"]=="fixture"]
    for c in calls:
        a=starts[c["tick"]]
        hits=[e for e in events if int(e["start"])<a+c["wall_ns"] and int(e["start"])+int(e["duration"])>a]
        require(len(hits)==c["fixture_writes"] and all(e["store"] in ("entities","region","poi")
                and int(e["bytes"])>0 for e in hits),"file classification")
        for k in ("region","entities","poi"):
            sizes=[int(e["bytes"]) for e in hits if e["store"]==k]
            c[k+"_calls"]=len(sizes)
            c[k+"_bytes"]=sum(sizes)
        yield c


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results",type=Path)
    base.lab.WORK.mkdir(exist_ok=True)
    measured(base.run,parser.parse_args().results)
