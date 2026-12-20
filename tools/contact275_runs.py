"""Trace real client collision iterators and matching server movement before the use gate."""
from pathlib import Path
from unittest.mock import patch
import service272_runs as prev
from service272_runs import base,lab,modified
import visit255_runs as v

EXP=lab.ROOT/"experiments/275"
JOBS=["0BM","0EM"]
CLIENT=EXP/"Watch.java.in"


def sources():
    return prev.sources()|{f.relative_to(lab.ROOT).as_posix():lab.digest(f)
             for f in (Path(__file__),EXP/"Plan.md",CLIENT,EXP/"Inbound.java")}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Vertical());",
         "vm.addTransformer(new Vertical());vm.addTransformer(new Inbound());")]}),EXP/"Inbound.java"]


def attach(home,client_agent,edits):
    target=home/"observer"
    target.mkdir()
    client,=modified([v.CLIENT],target,{"Receive.java":[
        ("    static PrintWriter events;",CLIENT.read_text(encoding="utf8")+"\n    static PrintWriter events;"),
        ("vm.addTransformer(new Receive());",
         'Watch.init(new File(new File(arg).getParentFile(),"contact.csv").getPath(),vm);vm.addTransformer(new Receive());'),
        ("if(chunk!=null)place(x);",
         'if(chunk!=null){Watch.note("chunk",0,x);place(x);}'),
        ("long call=epoch();",'Watch.note("predict",0,x);long call=epoch();')]})
    if edits:client.write_text(edits(client.read_text(encoding="utf8")),encoding="utf8",newline="\n")
    with patch.object(v,"CLIENT",client):
        return client_agent(home)


def trial(home,out,j,port,args,edits=None):
    original=v.client_agent
    with patch.object(v,"client_agent",lambda h:attach(h,original,edits)):
        info=prev.sample(home,out,j,port,args)
    base.record(home,out,j,"contact")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,trial)
