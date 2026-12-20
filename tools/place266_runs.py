"""Use a real survival client's vanilla item-use path on first chunk acceptance."""
from pathlib import Path
from unittest.mock import patch
import empty263_runs as d
import visit255_runs as v
from empty263_runs import lab,base,modified

EXP=lab.ROOT/"experiments/266"
CLIENT=EXP/"Use.java.in"
JAVA=EXP/"Use.java"
JOBS=["0BM","0EM"]


def sources():
    return d.sources()|{f.relative_to(lab.ROOT).as_posix():lab.digest(f)
                       for f in (Path(__file__),CLIENT,JAVA,EXP/"Plan.md")}


def instrument(paths,root):
    return [*modified(d.instrument(paths,root),root,{"Visit.java":[
        ("vm.addTransformer(new Visit());","vm.addTransformer(new Visit());vm.addTransformer(new Use());"),
        ("if(cache==null)init(server);","if(cache==null)init(server);\n        if(i==80)Use.equip(server);")
    ]}),JAVA]


def sample(home,out,j,port,args):
    client,=modified([v.CLIENT],home,{"Receive.java":[
        ("    static PrintWriter events;",CLIENT.read_text(encoding="utf8")+"\n    static PrintWriter events;"),
        ("        vm.addTransformer(new Receive());",
         '''        actions=new PrintWriter(new FileWriter(arg+".actions"),true);
        actions.println("x,began,call,end,px,result");
        vm.addTransformer(new Receive());'''),
        ("(chunk==null?0:1));","(chunk==null?0:1));\n        if(chunk!=null)place(x);")
    ]})
    with patch.object(v,"CLIENT",client):
        info=d.sample(home,out,j,port,args)
    (out/f"{j}-actions.csv").write_text((home/"receive.csv.actions").read_text(),encoding="ascii",newline="\n")
    capture=out/f"{j}-proof.csv"
    capture.write_text(capture.read_text(),encoding="ascii",newline="\n")
    players=sorted((home/"world/playerdata").glob("*.dat"))
    base.check(len(players)==2,"test players")
    for i,f in enumerate(players):(out/f"{j}-player{i}.bin").write_bytes(f.read_bytes())
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
