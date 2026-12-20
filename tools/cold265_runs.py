"""Run the Demo 12 fixed input while generating a real, unrelated region."""
import argparse
from contextlib import contextmanager
import csv
import os
from pathlib import Path
from unittest.mock import patch
import blank262_runs as b
import fixed257_runs as d
from fixed257_runs import r,lab,check

EXP=lab.ROOT/"experiments/265"
# The last directory name is the #257 restart target. No forecast tickets are used.
KIND={"shadow":"S","control":"B","lease":"E"}
SCHEDULE=[(k,"burst") for k in KIND]
ORIGINAL=d.sources
SCRIPT=d.script
TARGET="8192 -60 0"
BLOCK="minecraft:blue_ice"
LOAD="forceload add 8192 0"
DROP="forceload remove 8192 0"


def sources():
    return ORIGINAL()|b.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),EXP/"Plan.md")}


def script(group,arm):
    rows=SCRIPT("normal",arm).splitlines()
    rows.extend(["1 load "+LOAD,f"79 mark execute if loaded {TARGET} run setblock {TARGET} {BLOCK}",
        f"80 witness execute if loaded {TARGET} if block {TARGET} {BLOCK} run say PREVIEW_NEW","82 release "+DROP])
    return "".join(line+"\n" for line in sorted(rows,key=lambda x:int(x.split()[0])))


@contextmanager
def protocol():
    with patch.object(d,"sources",sources),patch.object(d,"script",script),patch.object(d,"SCHEDULE",SCHEDULE):
        yield


def run(args):
    enter=r.prior.Live.__enter__
    def start(s):
        if s.log.stem=="confirm":return enter(s)
        mode=KIND[s.log.stem.split("_")[0]]
        jar=s.home.parent/"blank.jar"
        if not jar.exists():b.agent(s.home.parent)
        flags=os.environ["JDK_JAVA_OPTIONS"]+f' "-javaagent:{jar.as_posix()}={mode},proof.csv"'
        with patch.dict(os.environ,JDK_JAVA_OPTIONS=flags):return enter(s)
    oldsave=r.save
    def save(s,out,stage):
        oldsave(s,out,stage)
        if stage!="confirm":
            rows=(s.home/"proof.csv").read_text(encoding="ascii")
            (out.parent/(stage+"-proof.csv")).write_text(rows,encoding="ascii",newline="\n")
            check("[Server] PREVIEW_NEW" in s.read(),"new site not ready")
            proof=list(csv.DictReader(rows.splitlines()))
            mode=KIND[stage.split("_")[0]]
            if mode!="B":
                check(proof and all(int(v["aborted"])==int(v["workerSuspect"])==0 for v in proof) and
                    any(v["rx"]=="16" and v["eligible"]=="1" for v in proof),"out of scope")
        else:
            check("[Server] RESTORED_NEW" in s.read(),"missing marker")
            (out.parent/"restart.txt").write_text("[Server] RESTORED_NEW\n",encoding="ascii",newline="\n")
        region=r.nbt.region((s.home/"world/region/r.16.0.mca").read_bytes())
        (out.parent/(stage+"-new.bin")).write_bytes(region[0])
    leave=r.prior.Live.__exit__
    def finish(s,*exc):
        if s.log.stem=="confirm" and exc[0] is None:
            try:
                s.sync(LOAD)
                for _ in range(80):
                    s.sync(f"execute if loaded {TARGET} if block {TARGET} {BLOCK} run say RESTORED_NEW")
                    if "[Server] RESTORED_NEW" in s.read():break
                s.sync(DROP,"save-all flush")
            finally:
                leave(s,*exc)
            return
        return leave(s,*exc)
    with protocol(),patch.object(r.prior.Live,"__enter__",start),patch.object(r.prior.Live,"__exit__",finish),\
            patch.object(r,"save",save):
        d.run(args)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("output","work","source"):parser.add_argument(name,type=Path)
    parser.add_argument("--new-hold",action="store_true")
    parser.add_argument("--port",type=int,default=25265)
    run(parser.parse_args())
