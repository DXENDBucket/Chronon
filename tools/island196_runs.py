"""Ablate compact ledger and exclusive world facts. Paced and sprint use one seed."""
import argparse
from pathlib import Path
import tempfile
from unittest.mock import patch

import bound192_runs as base
import switch183_runs as paced
from bound192_runs import lab,build,prev,check,direct

EXP=lab.ROOT/"experiments/196"
DENSE=lab.ROOT/"experiments/184/Dense.java"
WIRE=EXP/"Wire.java"
ISLAND=EXP/"Island.java"
JOBS=[m+str(i)+a for m,orders in (("S",("RCN","CNR","NRC")),("P",("RN","NR","RN")))
      for i,order in enumerate(orders) for a in order]


def sources():
    return base.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (DENSE,WIRE,ISLAND,Path(__file__),Path(paced.__file__))}


def adapted(folder):
    return base.modified([*base.adapted(folder),DENSE,WIRE,ISLAND],folder,{
        "Ledger.java":[("final class Ledger","class Ledger"),("private static int checksum","static int checksum")],
        "Dense.java":[("final class Dense","class Dense")],
        "Trial.java":[("return new Ledger(SIZE,Ledger.LIMIT,1);",
                       'return Boolean.getBoolean("chronon.bank")?new Wire():new Ledger(SIZE,Ledger.LIMIT,1);'),
            ("e.inserted++;","if(e.game.ownerFacts!=null) e.game.ownerFacts.deposited(i);\n            e.inserted++;"),
            ("if(opaque && valid!=null) Arrays.fill(valid,false);","""if(opaque && valid!=null) {
            Arrays.fill(valid,false);
            if(e.game.ownerFacts!=null) e.game.ownerFacts.revoke();
        }""")],
        "Engine.java":[("        game.reads=game.shortcuts=0;","""        game.crc=0;
        if(game.ownerFacts!=null) game.ownerFacts.resetCounters();
        game.reads=game.shortcuts=0;"""),
            ("plan.gate().veto(i,game.hold(port))",
             "plan.gate().veto(i,game.ownerFacts==null?game.hold(port):game.ownerFacts.redstone(game,port,i))")],
        "Adapter.java":[("    final boolean bound=","""    final Island ownerFacts=Agent.capture && Boolean.getBoolean("chronon.qa.trial") &&
        Boolean.getBoolean("chronon.exclusive") ? new Island() : null;
    int crc;
    final boolean bound="""),
            ("imageBytes+=4L*image.length;","imageBytes+=4L*image.length;\n        crc=image[image.length-1];"),
            ("        var box=object(p.in);\n        if (!allowed(box)) return -2;","""        int first=ownerFacts==null?0:ownerFacts.first(id);
        if(first==27) return 0;
        var box=object(p.in);
        if (!allowed(box)) return -2;"""),
            ("for(int i=0;i<27;i++) {\n            int have=count(box,i,cobble);","""for(int i=first;i<27;i++) {
            int have=count(box,i,cobble);
            if(ownerFacts!=null) Ledger.require(have==0 || (have==1 && i==26));"""),
            ("            b.take(id);","            if(ownerFacts!=null) ownerFacts.empty(id);\n            b.take(id);"),
            ("        return 0;\n    }\n    int give","""        if(ownerFacts!=null) ownerFacts.empty(id);
        return 0;
    }
    int give""")],
        "Agent.java":[("holds,image_B\\n","holds,image_B,bank,reuse,signals,clear,crc\\n"),
            ("append(e.game.imageBytes).append('\\n');","""append(e.game.imageBytes).append(',')
            .append(e.b instanceof Wire?1:0).append(',')
            .append(e.game.ownerFacts==null?0:e.game.ownerFacts.reuse).append(',')
            .append(e.game.ownerFacts==null?0:e.game.ownerFacts.signals).append(',')
            .append(e.game.ownerFacts==null?0:e.game.ownerFacts.clear).append(',')
            .append(e.game.crc).append('\\n');""")]})


def sample(home,out,j,port):
    server=prev.qa.Server
    def arm(*args):
        return server(*args,"-Dchronon.scan=true","-Dchronon.bound=true",
                      "-Dchronon.viewer="+("D" if j[-1]=="N" else "I"),
                      "-Dchronon.bank="+str(j[-1]!="R").lower(),
                      "-Dchronon.exclusive="+str(j[-1]=="N").lower())
    with patch.object(prev.qa,"Server",arm):
        (paced if j.startswith("P") else direct.base).sample(home,out,j,port)


def run(out,port):
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        manifest=sources()
        with patch.object(build,"JAVA",adapted(Path(tmp))),patch.multiple(
                prev,JOBS=JOBS,sample=sample,sources=lambda:manifest):
            prev.run(out,port)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--port",type=int,default=25578)
    args=p.parse_args()
    run(args.output,args.port)
