"""Add predetermined single-tick building attempts to both arms of 314."""
from pathlib import Path
from unittest.mock import patch
import flush314_runs as prev
from flush314_runs import base,lab,gate,modified,pointer,early

JOBS=prev.JOBS[:6]
EXP=lab.ROOT/"experiments/316"


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),EXP/"Plan.md")}


def instrument(paths,root):
    return modified(prev.instrument(paths,root),root,{
        "Use.java":[("stone_bricks 14","stone_bricks 28"),('("equipped",0,14,','("equipped",0,28,'),
                    ("(z!=3 && z!=4)","(z!=3 && z!=4 && z!=5 && z!=7)")],
        "Arrival.java":[("Visit.tick>400","Visit.tick>1000")]})


def sample(home,out,j,port,args):
    template=prev.prev.prev
    driver=template.driving
    def enable(src):
        text=driver(src)
        for old,new in [
           ("for(int z=3;z<=4;z++){","for(int z=3;z<=7;z++){"),
           ('            mark("replace",x,z);', """            int slot=(visit-141)%64;
            if(visit>=141 && visit<216 && (slot<4 || (slot>=8 && slot<11))
                    && site==x && attempt!=visit){
                attempt=visit;
                z=visit<205?5:7;
            }
            mark("replace",x,z);""")]:
            base.check(text.count(old)==1,"client schedule "+old)
            text=text.replace(old,new)
        return text
    with patch.object(template,"driving",enable):return prev.sample(home,out,j,port,args)


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
