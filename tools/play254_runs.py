"""Use #252 notification on disposable #248 gameplay and recovery servers only."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import play248_runs as prev
from play248_runs import STAGES,lab,build
from notify253_runs import JAVA,guarded

EXP=lab.ROOT/"experiments/254"
ORIGINAL=prev.sources


def sources():
    return ORIGINAL()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (JAVA,Path(__file__).with_name("notify253_runs.py"),Path(__file__).with_name("wake252_runs.py"),EXP/"Plan.md",Path(__file__))}


def compile_agent(work):
    target=work/"notification.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        folder=Path(tmp)
        src=folder/"src"
        src.mkdir()
        classes=folder/"classes"
        files=guarded([prev.GATE],src)
        code=prev.JAVA.read_text(encoding="utf8").replace(
            'Handoff.setup(vm);','if(Wake.clock)throw new IllegalStateException("clock");\n        Handoff.setup(vm);')
        agent=src/"PlayAgent.java"
        agent.write_text(code,encoding="utf8")
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",build.base.EXPORT,
                        "-d",classes,*files,agent],check=True)
        build.base.jar(target,classes,{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.PlayAgent\r\n\r\n"})
    return target


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=STAGES)
    for name in ("output","work","minecraft","client","version"):parser.add_argument(name,type=Path)
    parser.add_argument("--port",type=int,default=25754)
    with patch.object(prev,"sources",sources),patch.object(prev,"compile_agent",compile_agent):
        prev.collect(parser.parse_args())
