"""Alternate handoff and untouched game code on identical paid worlds without inner probes."""
from pathlib import Path
from unittest.mock import patch
import re
import pace233_runs as prev
from pace233_runs import base,modified,lab

EXP=lab.ROOT/"experiments/247"
JAVA=EXP/"Quiet.java"
GATE=EXP.parent/"246/Handoff.java"
JOBS=("0BRM 0ARM 1ARM 1BRM 2BRM 2ARM 0AHM 0BHM 0BRE 0ARE "
      "0AB 0BB 0BN 0AN 0AM 0BM 0BO 0AO").split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (GATE,JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Agent.java":[("Cover.premain(jvm);","Cover.premain(jvm);\n        Handoff.setup(jvm);"),
                      ("        Probe.end(engine,start,mid,end);","        Quiet.after(Loop.index);\n        Probe.end(engine,start,mid,end);")],
        "Pace.java":[("if(index<128", "if(islands==0 || index<128"),
                     ("if(i!=768)", "if(islands==0 || i!=768)")]
    }),GATE,JAVA]


def people(j):
    return "M" if len(j)==4 else j[-1]


def sample(home,out,j,port,args):
    runtime=base.online.client.runtime
    def bounded(*params):
        cmd,info=runtime(*params)
        base.check(cmd.count("-Xmx2G")==1,"client VM")
        return cmd.replace("-Xmx2G","-Xmx2G -Dsun.net.client.defaultReadTimeout=8000 "
                           "-Dsun.net.client.defaultConnectTimeout=8000"),info

    class Drain(base.b.Server):
        def wait(self,key,*params,**kwargs):
            answer=super().wait(key,*params,**kwargs)
            if key=="LIVE measured 768":
                super().wait("QUIET tail 768",timeout=120)
            return answer

    original=base.SAMPLE
    attach=base.attach
    def control(where,target,key,port,args):
        return original(where,target,key[:-1]+("S" if j[-1]=="E" else people(j)),port,args)
    def team(stack,s,args,arm,a):
        return attach(stack,s,args,arm,people(j))

    extra=("-Dislands233="+str(prev.ISLANDS[j[-2]] if len(j)==4 else 0),
           "-Dprobe246=false","-Dhandoff246="+str(j[1]=="A").lower())
    with patch.object(base.b,"Server",Drain),patch.object(base,"attach",team),patch.object(
            base,"SAMPLE",control),patch.object(base.online.client,"runtime",bounded):
        info=base.sample(home,out,j,port,args,extra=extra,scene="U")
    for name in ["tail247"]+(["pace233"] if len(j)==4 else []):base.record(home,out,j,name)
    for stem in ("handoff","life236","retry234","dispatch","cover"):
        base.check(not (home/(stem+".csv")).exists(),"unexpected trace "+stem)
    raw=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    lines=re.findall(r"(?:HANDOFF |QUIET tail |COVER site )[^\r\n]*",raw)
    (out/(j+"-mode.txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
