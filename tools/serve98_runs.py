"""Clear a real chunk dirty bit twice within one turn. Include an intentionally stale negative control."""
import argparse
from pathlib import Path
from unittest.mock import patch

import fuse97_runs as fast
import view96_runs as view
from view96_runs import d,lab,h,check,ref

EXP=lab.ROOT/"experiments/98"
JOBS=["0A98P","0A98C","0A98X"]


def plan(j):
    return [({"P":"control","C":"bound","X":"stale"}[j[-1]],1024,0,41)]


def stale():
    return ref.replace(fast.JAVA.read_text(encoding="utf8"),[
        ("static int calls,writes;","static boolean unsafe;\n    static int calls,writes,seen;"),
        ("calls=writes=0;","calls=writes=seen=0;"),
        ("calls++;","""calls++;
        if (unsafe) {
            int bit=1<<(x+4*z);
            if ((seen&bit)!=0) return;
            seen|=bit;
        }""")])


def sources():
    return view.sources() | fast.sources() | {Path(__file__).relative_to(lab.ROOT).as_posix():lab.digest(Path(__file__))}


def bench():
    return ref.replace(view.bench(),[
        ("static int age,","static int a,b;\n    static int age,"),
        ("checksum\\n","checksum,first,second\\n"),
        ("total,hash}","total,hash,a,b}"),
        ("pre=post=held=-1;","pre=post=held=a=b=-1; Fuse97.reset();"),
        ("pre=machines[1].progress();","""pre=machines[1].progress();
            var c=w.getChunkAt(pos[0]);
            check(c.isUnsaved());
            c.setUnsaved(false);"""),
        ("var removed=machines[2]", """var c=w.getChunkAt(pos[0]);
            a=c.isUnsaved()?1:0;
            c.setUnsaved(true);
            var removed=machines[2]"""),
        ("held=machines[2].progress();","""held=machines[2].progress();
            w.getChunkAt(pos[0]).setUnsaved(false);"""),
        ("int i=index(e.machine);\n        order=31*order+2*i;","""int i=index(e.machine);
        if (step==16 && i==3) {
            var c=w.getChunkAt(pos[0]);
            b=c.isUnsaved()?1:0;
            c.setUnsaved(true);
        }
        order=31*order+2*i;"""),
        ("if (step==16 && i==4) check(w.setBlockAndUpdate(pos[6].east(),Blocks.AIR.defaultBlockState()));",
         """if (step==16 && i==4) for (int j=5;j<=6;j++)
            check(w.setBlockAndUpdate(pos[j].east(),Blocks.AIR.defaultBlockState()));"""),
        ("if (step==19) place(pos[6].east(),Blocks.REDSTONE_BLOCK);",
         "if (step==19) for (int j=5;j<=6;j++) place(pos[j].east(),Blocks.REDSTONE_BLOCK);"),
        ('if (Files.readString(Path.of("plan.csv")).startsWith("direct,")) Term95.attach(w,N);',
         """String mode=Files.readString(Path.of("plan.csv")).split(",")[0];
        if (!mode.equals("control")) Fuse97.bind(w);
        Fuse97.unsafe=mode.equals("stale");
        Term95.attach(w,N);""")])


def core(folder,enabled):
    files=fast.core(folder,enabled)
    path=folder/"Fuse97.java"
    path.write_text(stale(),encoding="utf8",newline="\n")
    return [*files[:-1],path]


def run(out):
    with patch.object(fast.flow,"core",core):
        view.collect(out,JOBS,plan,sources(),bench(),[*d.JAVA,*view.JAVA],[*d.HOOKS,"Hopper96"],view.validate)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
