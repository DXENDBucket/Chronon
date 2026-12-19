"""Two people can witness different gates. Keep both in fixed chunks after warmup."""
from pathlib import Path
import re
import time
from unittest.mock import patch

import cells224_runs as prev
from cells224_runs import base,lab,instrument

EXP=lab.ROOT/"experiments/225"
A,B=(208.5,99.5),(223.5,111.5)
PATHS={"0VF":[A],"1VF":[B],"0VT":[A,B,A,B,A,B]}
JOBS=list(PATHS)
PROFILE=(8,5,False)
POS="data get entity ChrononTwo Pos"


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (Path(__file__),EXP/"Plan.md")}


def sample(home,out,j,port,args):
    path=PATHS[j]

    class Diagonal(base.b.Server):
        index=0

        def place(self):
            x,z=path[self.index]
            self.index+=1
            return super().sync(f"tp ChrononTwo {x} -60 {z} 0 39",POS)

        def sync(self,*commands):
            if self.index and commands[0].startswith("tp ChrononTwo "):
                base.check(commands==(f"tp ChrononTwo {base.MOVES[self.index-1]}.5 -60 3.5 0 39",),"move")
                return self.place()
            if base.b.OPEN in commands or "save-all flush" in commands:
                return super().sync(POS,*commands)
            return super().sync(*commands)

    def attach(stack,s,args,arm,a):
        people=base.ATTACH(stack,s,args,"M")
        s.place()
        time.sleep(6)
        return people

    with patch.dict(prev.PLAN,{j:PROFILE}),patch.object(base.b,"Server",Diagonal),patch.object(base,"attach",attach):
        info=prev.sample(home,out,j,port,args)
    log=(home/"trial.log").read_text(encoding="utf8",errors="replace")
    observations=re.findall(r"ChrononTwo has the following entity data: (\[[\d.\-d, ]+\])",log)
    base.check(len(observations)==len(path)+2,"missing position evidence")
    (out/(j+"-pos.txt")).write_text("".join(s+"\n" for s in observations),encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
