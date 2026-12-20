"""Paired first-touch tests without the per-motion diagnostics of 275 and 276."""
from pathlib import Path
import json
import shutil
from unittest.mock import patch
import repeat270_runs as ordinary
import service272_runs as host
import layer276_runs as prev
from layer276_runs import base,check,lab,pointer

EXP=lab.ROOT/"experiments/277"
WATCH=EXP/"Watch.java.in"
JOBS="0BM 1BM 3BM 2BM 4BM 5BM 6EM 7EM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in
                           (Path(__file__),EXP/"Plan.md",WATCH)}


def lean(source,floor,enabled):
    layer=prev.CELLS.read_text(encoding="utf8").replace("__FLOOR__",str(floor)).replace("__ENABLED__",str(enabled).lower())
    trace=prev.prev.CLIENT.read_text(encoding="utf8")
    check(source.count(trace)==1 and source.count('Watch.note("chunk",0,x);')==1,"observer template")
    return (source.replace(trace,layer+"\n"+WATCH.read_text(encoding="utf8"))
            .replace('Watch.note("chunk",0,x);','Layer.verify(x,chunk);')
            .replace('Watch.note("predict",0,x);',""))


def trial(home,out,j,port,args):
    proof=prev.contract(home/"world")
    armed=bool(int(j[0])%2)
    original=prev.prev.v.client_agent
    def client(h):
        return prev.prev.attach(h,original,lambda src:lean(src,proof["floor"],armed))
    with patch.object(prev.prev.v,"client_agent",client):
        # Use the original pool in both arms. No Inline trial wrapper, scheduling stays disabled.
        info=ordinary.sample(home,out,j,port,args)
    if j=="1BM":
        where=home.parent.parent/"stopped"/j
        shutil.copytree(home/"world",where/"world")
        shutil.copyfile(home/"server.properties",where/"server.properties")
    base.record(home,out,j,"inline")
    prev.receipts(home,out,j)
    (out/(j+"-proof.json")).write_text(json.dumps(proof)+"\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,host.instrument,trial)
