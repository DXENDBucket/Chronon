"""Reuse only identities of machines and output barrels, never a post-event room decision."""
import argparse
from pathlib import Path
from unittest.mock import patch
import orbit103_runs as orbit
from orbit103_runs import lab,view,fast,ref,d,plan,h,check

EXP=lab.ROOT/"experiments/105"
JAVA=[EXP/"Era105.java",EXP/"Output105.java"]
JOBS=["0A105P","0A105C"]
BIND="for (int i=0;i<live;i++) ((Era105)(Object)machines[i]).chronon$bind(out[i]);"


def sources():
    return orbit.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (*JAVA,Path(__file__))}


def bench():
    return ref.replace(orbit.bench(),[
        ("Term95.attach(w,N);","{ Term95.attach(w,N); "+BIND.replace("live","N")+" }"),
        ("hits,bulk\\n","hits,bulk,reused,swapped,spill\\n"),
        ("static int age,","static int swapped,spill;\n    static int age,"),
        ("Phase103.bulk=Delta100.hits=0;","Phase103.bulk=Delta100.hits=Era105.Stats.reads=swapped=spill=0;"),
        ("Delta100.hits,Phase103.bulk}","Delta100.hits,Phase103.bulk,Era105.Stats.reads,swapped,spill}"),
        ("before++;","""before++;
        if (step==16 && i==3) out[i].setItem(0,new ItemStack(Items.STONE,64));
        if (step==16 && i==4) {
            var p=pos[5].below();
            var old=out[5];
            check(old.isEmpty() && w.setBlockAndUpdate(p,Blocks.AIR.defaultBlockState()));
            place(p,Blocks.BARREL);
            out[5]=(BarrelBlockEntity)w.getBlockEntity(p);
            check(old.isRemoved() && old!=out[5]);
            swapped=1;
        }"""),
        ("made++;","""made++;
        if (step==16 && i==3) {
            spill=out[i].getItem(1).getCount();
            check(out[i].getItem(0).getCount()==64 && spill==1);
            out[i].setItem(0,ItemStack.EMPTY);
        }""")])


def run(out):
    with patch.object(fast.flow,"core",orbit.core):
        view.collect(out,JOBS,plan,sources(),bench(),[*d.JAVA[1:],*view.JAVA,*JAVA],
                     [*d.HOOKS,"Hopper96","Clock100",*orbit.HOOKS,"Output105"],view.validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
