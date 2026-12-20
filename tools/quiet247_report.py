"""Repeat the timing intervention without individual task tracing."""
from collections import defaultdict
from unittest.mock import patch
import quiet247_runs as d
from handoff246_report import r,check,read,write,cli,pairs,pressure,differences
import pace233_report as pace


def one(tables,path,j):
    mode=(path/(j+"-mode.txt")).read_text(encoding="ascii").splitlines()
    check(mode==["HANDOFF "+("true false 8 3" if j[1]=="A" else "false false 0 0"),"QUIET tail 768"],"mode")
    cmds=read(path/(j+"-pace233.csv.gz")) if len(j)==4 else []
    targets=pace.validate(cmds,d.prev.ISLANDS[j[2]]) if len(j)==4 else None
    team=r.people(d.people(j))
    with patch.object(r,"people",lambda _:team):
        result=r.one(path,j,quiet=True,second_positions=targets)
    check(all(t["ns"]<=v["body"] for t,v in zip(cmds,result[1])),"command clock")
    r.summarize(tables,j,result,default_space=False)
    pressure(tables,j,result)
    tail=read(path/(j+"-tail247.csv.gz"))
    check(len(tail)==768 and all(t["tail"]==i and t["span"]>0 and t["alloc"]>=0
          for i,t in enumerate(tail,1)),"tail")
    for s in range(6):
        rows=tail[s*128:(s+1)*128]
        tables["tail"].append(dict(job=j,stage=6+s,wall_ms=sum(t["span"] for t in rows)/1e6,
            alloc=sum(t["alloc"] for t in rows),max_B=max(t["alloc"] for t in rows)))
    return result


def report(root,out):
    tables=defaultdict(list)
    path=root/"runs"
    files=r.names(d.JOBS,d.people)
    for j in d.JOBS:
        files.remove(j+"-cover.csv.gz")
        if len(j)==4:files.append(j+"-pace233.csv.gz")
        files+=[j+"-mode.txt",j+"-tail247.csv.gz"]
    r.metadata(path,files,d.JOBS,d.sources(),d.people)
    tables["stock"].append(r.prev.old.seed(path))
    for j in d.JOBS:one(tables,path,j)
    pairs(tables,d.JOBS)
    differences(tables,path,d.JOBS,cover=False)
    write(tables,out)


if __name__=="__main__":cli(report)
