"""Attach an extra agent on the isolated Demo 12 gameplay servers only."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import client12_play as play
import relay237_runs as relay
from relay237_runs import check, lab, build

EXP=lab.ROOT/"experiments/248"
JAVA=EXP/"PlayAgent.java"
GATE=EXP.parent/"246/Handoff.java"
STAGES={"play":["visit","cold"],
        "relay":["hold",*relay.ARMS,"confirm","produce","resume","restart","contest","cold"]}


def sources():
    return play.sources()|relay.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                    for p in (GATE,JAVA,EXP/"Plan.md",Path(__file__))}


def compile_agent(work):
    target=work/"handoff.jar"
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        subprocess.run([lab.BIN/"javac","-proc:none","--add-exports",build.base.EXPORT,
                        "-d",tmp,GATE,JAVA],check=True)
        build.base.jar(target,Path(tmp),{"META-INF/MANIFEST.MF":
            b"Manifest-Version: 1.0\r\nPremain-Class: chronon.live.PlayAgent\r\n\r\n"})
    return target


def collect(args):
    root=args.output.resolve()
    work=args.work.resolve()
    for path in (root,work):
        check(path.is_relative_to(lab.WORK.resolve()) and not path.exists(),"choose new local paths")
    root.mkdir(parents=True)
    work.mkdir(parents=True)
    agent=compile_agent(work)
    ctrl=play.qa.Live
    check(ctrl is relay.prior.Live,"controller")
    enter=ctrl.__enter__
    stages=[]
    def with_agent(s):
        stage=s.log.stem
        check(stage==STAGES[args.mode][len(stages)],"unexpected server "+stage)
        target=root/(stage+".status")
        option=f'"-javaagent:{agent.as_posix()}={target.as_posix()}"'
        flags=os.environ.get("JDK_JAVA_OPTIONS","")+" "+option
        # Only the live.py subprocess inherits the additional launcher option.
        with patch.dict(os.environ,JDK_JAVA_OPTIONS=flags.strip()):
            result=enter(s)
        stages.append(stage)
        return result

    with patch.object(ctrl,"__enter__",with_agent):
        if args.mode=="play":
            play.run(argparse.Namespace(**(vars(args)|dict(output=root/"data",install_only=False,
                                                         installer=play.build.RELEASE))))
        else:
            relay.run(root/"data",work/"relay",args.port)
    check(stages==STAGES[args.mode],"missing stages")
    for stage in stages: check((root/(stage+".status")).is_file(),"agent missing "+stage)
    meta=dict(server_stages=stages,mode=args.mode,agent=lab.digest(agent),sources=sources(),files=lab.manifest(root))
    (root/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="ascii",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode",choices=STAGES)
    for name in ("output","work","minecraft","client","version"):parser.add_argument(name,type=Path)
    parser.add_argument("--port",type=int,default=25748)
    collect(parser.parse_args())
