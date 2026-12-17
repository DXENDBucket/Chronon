"""Test an ownership proof for the filled prefix of a stone output barrel."""
import argparse
from pathlib import Path
from unittest.mock import patch

import refill116_runs as live
from refill116_runs import lab,check,view,d,orbit,era,ref,h,fast

EXP=lab.ROOT/"experiments/118"
JAVA=[EXP/"Prefix118.java",EXP/"Slots118.java"]
HOOKS=["Slots118","Room118"]
TRACK=EXP.parent/"56/Tracked56.java"
JOBS=["0A118P","0A118C","0A118X"]


def sources():
    return live.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                             for p in (Path(__file__),*JAVA,TRACK)}


def tracked():
    return ref.replace(TRACK.read_text(encoding="utf8"),[
        ("private int mask;","""private int mask,full;
    public boolean encoding;
    public int full() { return full; }
    public void claim(int slot,ItemStack fresh) {
        if (super.get(slot)==fresh) full|=1<<slot;
    }

    @Override public ItemStack get(int slot) {
        if (full!=0 && !encoding && !Prefix118.inspecting && !Prefix118.blind) full&=~(1<<slot);
        return super.get(slot);
    }"""),
        ("int bit=1<<slot;","int bit=1<<slot;\n        full&=~bit;")])


def include():
    jar=ref.jar

    def replace(folder,a,java,hooks):
        check(java.count(TRACK)==1,"tracker")
        enhanced=folder/"Tracked56.java"
        enhanced.write_text(tracked(),encoding="utf8",newline="\n")
        return jar(folder,a,[*(enhanced if p==TRACK else p for p in java),*JAVA],[*hooks,*HOOKS])

    return patch.object(ref,"jar",replace)


def plan(j):
    return [("prefix"+j[-1],1024,0,41)]


def bench():
    src=live.bench()
    src=src[:src.index("    static void snapshot()")]+src[src.index("    public static void tail("):]
    return ref.replace(src,[
        ("static int age,", """static final ItemStack[] kept=new ItemStack[N],held=new ItemStack[N];
    static int age,"""),
        ("direct=mode.endsWith(\"C\");", """direct=true;
            Prefix118.enabled=!mode.endsWith("P");
            Prefix118.blind=mode.endsWith("X");"""),
        ("Term95.attach(world,N);","""Term95.attach(world,N);
            for (int i=0;i<N;i++) {
                held[i]=ItemStack.EMPTY;
                for (int j=0;j<23;j++) Prefix118.put(out[i],j,new ItemStack(Items.STONE,64));
            }
            kept[3]=new ItemStack(Items.STONE,64);
            out[3].setItem(0,kept[3]);
            out[7].setItem(23,new ItemStack(Items.STONE,63));"""),
        ("rank=0;","rank=0; Prefix118.reset();"),
        ("before[i]=++rank;","""before[i]=++rank;
        if (step==16) switch (i) {
            case 0 -> held[i]=out[i].getItem(0).split(1);
            case 1 -> kept[i]=out[i].getItem(0);
            case 2 -> e.setCanceled(true);
            case 3 -> held[i]=kept[i].split(1);
            case 4 -> held[i]=out[i].removeItemNoUpdate(0);
        }
        if (step==24 && i==1) held[i]=kept[i].split(1);
        if (!held[i].isEmpty()) out[i].setChanged();"""),
        ("Phase103.audit=true;","Phase103.audit=Prefix118.inspecting=true;"),
        ("Phase103.audit=false;","Phase103.audit=Prefix118.inspecting=false;"),
        ("check(a+b+c+d==6);","check(a+b+c+d+held[i].getCount()==6+23*64+(i==7?63:0));"),
        ("entering,leaving\\n","entering,leaving,slot0,slot23,slot24,held,prefix,reads,skips\\n"),
        ("entering[i],leaving[i]}","""entering[i],leaving[i],out[i].getItem(0).getCount(),out[i].getItem(23).getCount(),
                    out[i].getItem(24).getCount(),held[i].getCount(),Prefix118.first(out[i]),Prefix118.reads,Prefix118.skips}"""),
        ("            snapshot();","")])


def validate(rows,j):
    check(len(rows)==41*1024 and all(r["step"]*1024+r["id"]==i for i,r in enumerate(rows)),"timeline")


def run(out):
    with include(),patch.object(fast.flow,"core",live.core):
        view.collect(out,JOBS,plan,sources(),bench(),[*d.JAVA[1:],*view.JAVA,*era.JAVA],
                     [*d.HOOKS,"Hopper96","Clock100",*orbit.HOOKS,"Output105"],validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
