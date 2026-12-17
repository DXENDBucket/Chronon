"""A group clock owns ordinary ticks, with native observations before and after a saved checkpoint."""
import argparse
from pathlib import Path
from unittest.mock import patch

import refill116_runs as previous
import switch113_runs as groups
from refill116_runs import lab,ref,check,view,fast

EXP=lab.ROOT/"experiments/125"
PHASE=EXP/"Phase103.java"
VIEWS=EXP/"Views125.java"
JOBS=[f"{i}A125{k}" for i in range(3) for k in "PC"]
SOURCE=previous.sources
BUILD=view.build
NATIVE=previous.bench


def sources():
    return SOURCE() | groups.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                                         for p in (Path(__file__),PHASE,VIEWS)}


def plan(j):
    return [(("resume" if j[0]=="1" else "edit" if j[0]=="2" else "live")+j[-1],1024,0,
             27 if j[0]=="1" else 41)]


def generate(folder,observe):
    files=groups.generated(folder)
    term=files[0]
    code=term.read_text(encoding="utf8")
    if observe:
        code=ref.replace(code,[("if (level!=world || !active","Bench49.observe(level,list); if (level!=world || !active")])
    # Do not retire this world's interval when a different dimension runs.
    code=code.replace("return list.iterator();","{ if (level==world) Phase103.release(); return list.iterator(); }")
    code=code.replace("return list.listIterator(","{ Phase103.release(); return list.listIterator(")
    for tail in ("2*i","2*i+1","2*i+2"):
        code=code.replace("list.listIterator("+tail+");","list.listIterator("+tail+"); }")
    term.write_text(code,encoding="utf8",newline="\n")
    return [term,files[1],PHASE,*files[3:],VIEWS]


def core(folder,enabled):
    files=fast.core(folder,enabled)
    epoch=folder/"Epoch67.java"
    code=ref.replace(epoch.read_text(encoding="utf8"),[
        ("public static void clear() {","public static void clear() { Phase103.release();")])
    epoch.write_text(code,encoding="utf8",newline="\n")
    return [*files,*generate(folder,True)]


def build(folder,a,source,java,mix):
    return BUILD(folder,a,source,java,[*mix,"Work125","View125"])


def bench():
    return ref.replace(NATIVE(),[
        ("static boolean active,reload,direct;","static boolean active,reload,direct,edit;\n    static int seen,backing;"),
        ("reload=mode.startsWith", 'edit=mode.startsWith("edit"); reload=mode.startsWith'),
        ("if (direct) {","""if (edit) for (int i=512;i<N;i++)
            ((Pipe100)(Object)hoppers[i]).chronon$step(world.getGameTime(),2);
        if (direct) {"""),
        ("rank=0;","""rank=0;
        seen=backing=-1;
        Phase103.shared=Phase103.expanded=0;
        if (edit && step==19) {
            place(pos[6].east(),Blocks.REDSTONE_BLOCK);
            place(pos[6].west(),Blocks.REDSTONE_BLOCK);
        }"""),
        ("entering[i]=e.machine.getItem(0).getCount();","""if (edit && step==16 && i==0) {
            seen=machines[512].progress();
            backing=((Phase103.Raw)(Object)machines[512]).chronon$stale();
            check(seen==6);
            in[512].setItem(1,machines[512].removeItem(0,1));
        }
        if (edit && step==16 && i==1) e.setCanceled(true);
        if (edit && step==16 && i==4) {
            check(world.setBlockAndUpdate(pos[6].east(),Blocks.AIR.defaultBlockState()));
            check(world.setBlockAndUpdate(pos[6].west(),Blocks.AIR.defaultBlockState()));
        }
        Phase103.audit=true;
        entering[i]=e.machine.getItem(0).getCount();
        Phase103.audit=false;"""),
        ("leaving[i]=e.machine.getItem(0).getCount();","""Phase103.audit=true;
        leaving[i]=e.machine.getItem(0).getCount();
        Phase103.audit=false;"""),
        ("entering,leaving\\n","entering,leaving,raw_work,raw_cool,raw_time,shared,expanded,seen,backing\\n"),
        ("h.chronon$cool(),","Phase103.cool(hoppers[i],h.chronon$cool()),"),
        ("h.chronon$time()==world.getGameTime()","hoppers[i].getLastUpdateTime()==world.getGameTime()"),
        ("entering[i],leaving[i]}","""entering[i],leaving[i],
                    ((Phase103.Raw)(Object)machines[i]).chronon$stale(),h.chronon$cool(),h.chronon$time(),
                    Phase103.shared,Phase103.expanded,seen,backing}""")])


def run(out,jobs=JOBS):
    with patch.multiple(previous,JOBS=jobs,bench=bench,plan=plan,core=core,sources=sources),patch.object(view,"build",build):
        previous.run(out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
