"""Measure shorter registrations at identical wall-clock gates. Never change the quota."""
from pathlib import Path
import re
from unittest.mock import patch
import retry234_runs as prev
from retry234_runs import base,modified,lab

EXP=lab.ROOT/"experiments/239"
JAVA=EXP/"Direct.java"
JOBS="0BDM 0ADM 0BRM 0ARM 1ARM 1BRM 2BRM 2ARM 0AHM 0BHM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Agent.java":[("Retry.premain(jvm);","if(Direct.audit) Retry.premain(jvm);\n        Direct.premain(jvm);"),
                      ("Retry.after(Loop.index);","if(Direct.audit) Retry.after(Loop.index);\n        Direct.after(Loop.index);")],
        "Loop.java":[("Retry.step(index);","Direct.measured(index);\n        if(Direct.audit) Retry.step(index);")],
        "Retry.java":[("if(tail<128)","if(tail<384)"),("RETRY tail 128","RETRY tail 384"),
                      ("        start=now;","        Direct.step=index+1;\n        start=now;")]
    }),JAVA]


def sample(home,out,j,port,args):
    audit=j[2]=="D"
    runtime=base.online.client.runtime
    def bounded(*params):
        # Bound an unrelated HTTPS resource read during client startup, in both arms.
        cmd,info=runtime(*params)
        base.check(cmd.count("-Xmx2G")==1,"client VM")
        return cmd.replace("-Xmx2G","-Xmx2G -Dsun.net.client.defaultReadTimeout=8000 "
                           "-Dsun.net.client.defaultConnectTimeout=8000"),info
    class Drain(base.b.Server):
        def wait(self,key,*params,**kwargs):
            answer=super().wait(key,*params,**kwargs)
            if key=="LIVE measured 768":super().wait("DIRECT tail 384",timeout=90)
            return answer

    def attach(stack,s,args,arm,a):
        return base.ATTACH(stack,s,args,"M")
    extra=("-Dislands233="+("2" if j[2]=="H" else "8"),
           "-Daudit239="+str(audit).lower(),"-Ddirect239="+str(j[1]=="A").lower())
    with patch.object(base.b,"Server",Drain),patch.object(base,"attach",attach),patch.object(
            base.online.client,"runtime",bounded):
        info=base.sample(home,out,j,port,args,extra=extra,scene="M" if audit else "U")
    for name in ["tail239","pace233"]+(["retry234","tags239"] if audit else []):
        base.record(home,out,j,name)
    if not audit:
        base.check(not any((home/f).exists() for f in ("tags239.csv","retry234.csv","cover.csv")),"unexpected audit")
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    lines=re.findall(r"(?:DIRECT |RETRY |COVER site |PACK )[^\r\n]+",log)
    (out/(j+"-mode.txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return info


def verify(path,j):
    from direct239_report import one
    from collections import defaultdict
    one(defaultdict(list),path,j)


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample,verify)
