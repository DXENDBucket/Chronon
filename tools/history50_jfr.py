"""Four isolated JFR processes. Only sanitized event columns leave the disposable server."""
import argparse
import gzip
from pathlib import Path
import tempfile
from unittest.mock import patch

import history50_runs as main
from history50_runs import EXP, host, lab, check

TRACE=EXP/"Trace50.java"
JOBS=["jBI","jAF","jAI","jBF"]


def transform():
    code=host.JAVA[0].read_text(encoding="utf8")
    for old,new in [
        ("if (++age<60) return;", "if (++age==30) Trace50.start();\n        if (age<60) return;"),
        ("begin=System.nanoTime();","Trace50.begin(age);\n        begin=System.nanoTime();"),
        ("long end=System.nanoTime();","long end=System.nanoTime();\n        Trace50.end();"),
        ('Files.writeString(Path.of("ticks.csv"),log);','Trace50.finish();\n                Files.writeString(Path.of("ticks.csv"),log);')
    ]:
        check(code.count(old)==1,"instrumentation drift")
        code=code.replace(old,new)
    return code


def sources():
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (TRACE,Path(__file__))}


def run(out):
    meta=main.config(JOBS)
    meta["sources"].update(sources())
    out.mkdir(exist_ok=False,parents=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        source,jars=main.setup(tmp)
        diag=tmp/"diagnostic"
        diag.mkdir()
        code=diag/"Bench49.java"
        code.write_text(transform(),encoding="utf8",newline="\n")
        meta["generated"]=lab.digest(code)
        with patch.object(host,"JAVA",[code,host.JAVA[1],TRACE]):
            jars["time"]=host.probes(diag,jars["A"])["time"]
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        meta["warnings"]={}
        for job in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                work=Path(folder)
                meta["warnings"][job]=main.execute(work,source,jars,job,out)
                events=(work/"events.csv").read_bytes()
                check(b"Tick50," in events and b"Compilation," in events and b"DataLoss," not in events,"trace")
                (out/(job+"-events.csv.gz")).write_bytes(gzip.compress(events,mtime=0))
    main.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
