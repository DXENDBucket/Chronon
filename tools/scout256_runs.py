"""One temporary FULL ticket per anticipated destination. No change to teleport or use."""
from pathlib import Path
import entity_nbt as nbt
import visit255_runs as prev
from visit255_runs import lab,base,modified

EXP=lab.ROOT/"experiments/256"
JAVA=EXP/"Scout.java"
JOBS="0BM 0PM 1PM 1BM 2BM 2PM 0WM".split()


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                           for p in (JAVA,EXP/"Plan.md",Path(__file__),Path(nbt.__file__))}


def instrument(paths,root):
    return [*modified(prev.instrument(paths,root),root,{
        "Visit.java":[("vm.addTransformer(new Visit());","vm.addTransformer(new Visit());vm.addTransformer(new Scout());"),
                      ("if(i==760","Scout.control(i);\n        if(i==760"),
                      ("long[8]","long[10]"),("cx>224","cx>288")]
    }),JAVA]


def sample(home,out,j,port,args):
    info=prev.sample(home,out,j,port,args)
    for i in (8,9):
        region=home/f"world/region/r.{i}.0.mca"
        data=region.read_bytes() if region.is_file() else b""
        records=nbt.region(data) if data else {}
        (out/f"{j}-unvisited{i}.bin").write_bytes(records.get(0,b""))
        (out/f"{j}-unvisited{i}.txt").write_text(f"{len(data)} {len(records)}\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    base.collect(base.args(JOBS),JOBS,sources,instrument,sample)
