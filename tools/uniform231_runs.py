"""Intervene inside vanilla PalettedContainer.pack during real two-player unloads."""
from pathlib import Path
from unittest.mock import patch
import re
import cover219_runs as base
from cover219_runs import lab,modified,check

EXP=lab.ROOT/"experiments/231"
JAVA=EXP/"Uniform.java"
JOBS="0VT 0BT 0LT 1LT 1BT 2BT 2LT".split()
MODES={"V":"verify","B":"off","L":"live"}


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,EXP/"Plan.md",Path(__file__))}


def instrument(paths,root):
    # Keep the immutable cable coordinates in BOTH arms to control #227.
    return [*modified(base.instrument(paths,root),root,{
        "Agent.java":[("Cover.premain(jvm);","Cover.premain(jvm);\n        Uniform.premain(jvm);")],
        "Loop.java":[("Cover.step(index);","Uniform.step(index);\n        Cover.step(index);")],
        "Engine.java":[("        long start=System.nanoTime();\n        trunks.scan(layout,game);",
                        "        Uniform.cursor=0;\n        long start=System.nanoTime();\n        trunks.scan(layout,game);")],
        "MappedAccess.java":[("    public boolean cable(","    private final jd[] positions=new jd[32768];\n    public boolean cable("),
            ("var p=new jd(x,y,z);","""int i=chronon.live.Uniform.cursor++;
        jd p=i<positions.length?positions[i]:null;
        if(p==null || p.u()!=x || p.v()!=y || p.w()!=z) {
            p=new jd(x,y,z);
            if(i<positions.length) positions[i]=p;
        }""")]}),JAVA]


def sample(home,out,j,port,args):
    mode=MODES[j[1]]
    extra=("-Duniform231="+mode,)
    if mode=="verify":
        info=base.sample(home,out,j,port,args,extra=extra)
        base.record(home,out,j,"uniform231")
    else:
        # Keep the five movement signals but disable the inner #219 hooks.
        class Moves(base.b.Server):
            def wait(self,key,*params,**kwargs):
                if key=="LIVE measured 768":
                    for gate,x in enumerate(base.MOVES,1):
                        super().wait("MOVE gate "+str(128*gate),timeout=60)
                        self.sync(f"tp ChrononTwo {x}.5 -60 3.5 0 39")
                return super().wait(key,*params,**kwargs)

        def attach(stack,s,args,arm,a):
            return base.ATTACH(stack,s,args,"M")
        with patch.object(base,"attach",attach),patch.object(base.b,"Server",Moves):
            info=base.sample(home,out,j,port,args,extra=extra,scene="U")
    text=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    lines=re.findall(r"PACK (?:measured|installed|array) [^\r\n]+",text)
    (out/(j+"-pack.txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return info


def verify(out,j):
    from uniform231_report import one
    one(out,j)


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample,verify)
