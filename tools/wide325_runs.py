"""Also follow tasks without an outstanding unload ticket once they queue a FULL dependency."""
from pathlib import Path
import sys
import reply325_runs as d
from reply325_runs import base,lab,modified,JOBS,TRACE,run,sample,DETAIL
EXP=d.EXP/"wide"

def sources():
    return d.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),d.EXP/"Wide.md")}

def instrument(paths,root):
    old="""        if(t==null || !t.watched) return;
        synchronized(Life.class) {
            waits.computeIfAbsent"""
    new="""        if(t==null || (!t.watched && status!=11)) return;
        synchronized(Life.class) {
            if(!t.watched) {
                t.watched=true;
                out.println(step+","+(System.nanoTime()-zero)+",task,"+t.id+",0,"+t.x+","+t.z+","+t.r+","+t.goal+",0");
            }
            waits.computeIfAbsent"""
    return modified(d.instrument(paths,root),root,{"Dependency.java":[(old,new)]})

if __name__=="__main__":run(sys.modules[__name__])
