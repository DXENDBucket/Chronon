"""Trace only synchronous ChunkMap.save spans in two isolated history controls."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch
import zipfile

import history50_runs as main
from history50_runs import EXP, host, lab, check

TRACE=EXP/"Save50.java"
JOBS=["sAI","sBI"]


def transform():
    code=host.JAVA[0].read_text(encoding="utf8")
    span=r'''
    static final StringBuilder spans=new StringBuilder("tick,x,z,start_ns,duration_ns,ok\n");
    static Thread owner;
    static long entered;
    static int cx,cz;
    public static void startSave50(int x,int z) {
        if (!active) return;
        check(Thread.currentThread()==owner && entered==0 && start==0,"save head");
        cx=x;
        cz=z;
        entered=System.nanoTime();
    }
    public static void endSave50(boolean success) {
        if (!active) return;
        long end=System.nanoTime();
        check(Thread.currentThread()==owner && entered!=0 && start==0,"save tail");
        spans.append(age).append(',').append(cx).append(',').append(cz).append(',')
             .append(entered-begin).append(',').append(end-entered).append(',')
             .append(success?1:0).append('\n');
        entered=0;
    }
'''
    for old,new in [
        ("static boolean active;", "static boolean active;"+span),
        ("active=true;","owner=Thread.currentThread();\n        active=true;"),
        ("active=false;",'active=false;\n        check(entered==0,"unfinished save");'),
        ('Files.writeString(Path.of("ticks.csv"),log);',
         'Files.writeString(Path.of("save.csv"),spans);\n                Files.writeString(Path.of("ticks.csv"),log);')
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
            probe=host.probes(diag,jars["A"])["time"]
        jars["time"]=diag/"spans.jar"
        with zipfile.ZipFile(probe) as src,zipfile.ZipFile(jars["time"],"w") as dst:
            for name in src.namelist():
                data=src.read(name)
                if name=="guard49.mixins.json":
                    conf=json.loads(data)
                    conf["mixins"].append("Save50")
                    data=json.dumps(conf).encode()
                dst.writestr(zipfile.ZipInfo(name),data)
        meta["jars"]={k:lab.digest(v) for k,v in jars.items()}
        meta["warnings"]={}
        for job in JOBS:
            with tempfile.TemporaryDirectory(dir=tmp) as folder:
                work=Path(folder)
                meta["warnings"][job]=main.execute(work,source,jars,job,out)
                shutil.copyfile(work/"save.csv",out/(job+"-save.csv"))
    main.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
