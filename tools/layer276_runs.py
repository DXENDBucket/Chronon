"""Supply only the originally missing collision cell in a certified fresh flat fixture."""
import gzip
import json
from pathlib import Path
import entity_nbt as nbt
import contact275_runs as prev
from contact275_runs import lab,base
import qa_pointer as pointer
from qa_cursor.watch import Watch

EXP=lab.ROOT/"experiments/276"
CELLS=EXP/"Layer.java.in"
JOBS=["0EM","0BM"]
check=base.check


def sources():
    return prev.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p) for p in (
        Path(__file__),CELLS,EXP/"Plan.md",Path(pointer.__file__),pointer.JAVA,pointer.JAVA.parent/"watch.py")}


def contract(world):
    # This is the private fixture's generator and closed writer set, not a detector for arbitrary saves.
    lvl=world/"level.dat"
    meta=nbt.compound(gzip.decompress(lvl.read_bytes()))[b"Data"][1]
    dim=meta[b"WorldGenSettings"][1][b"dimensions"][1][b"minecraft:overworld"][1]
    gen=dim[b"generator"][1]
    options=gen[b"settings"][1]
    check(dim[b"type"][1]==b"minecraft:overworld" and gen[b"type"][1]==b"minecraft:flat" and
          options[b"features"]==options[b"lakes"]==(1,b"\0") and
          options[b"biome"][1]==b"minecraft:plains","not our flat fixture")
    layers=[(v[b"block"][1].decode("ascii"),int.from_bytes(v[b"height"][1],"big",signed=True))
            for v in options[b"layers"][1][1]]
    check(layers==[("minecraft:bedrock",1),("minecraft:dirt",2),("minecraft:grass_block",1)],"unknown support")
    for i in range(1,8):
        check(not (world/f"region/r.{i}.0.mca").exists(),"not fresh")
    return dict(level=lab.digest(lvl),floor=-64+sum(h for _,h in layers)-1,material=layers[-1][0])


def edits(source,floor,enabled=True):
    layer=CELLS.read_text(encoding="utf8").replace("__FLOOR__",str(floor)).replace("__ENABLED__",str(enabled).lower())
    for old,new in [
        ("public static final class Watch",layer+"\n    public static final class Watch"),
        ('file=new PrintWriter(new FileWriter(path));',
         'Layer.init(new File(new File(path).getParentFile(),"layer.csv").getPath());file=new PrintWriter(new FileWriter(path));'),
        ("if(px<512 || px>3600)return;","Layer.prepare();if(px<512 || px>3600)return;"),
        ('Watch.note("chunk",0,x);','Layer.verify(x,chunk);Watch.note("chunk",0,x);'),
        ('method("lookup","(Ljava/lang/Object;III)V");',
         '''method("lookup","(Ljava/lang/Object;III)V");
                                coords();
                                mv.visitMethodInsn(INVOKESTATIC,"chronon/visit/Receive$Layer","lookup",
                                    "(Ljava/lang/Object;III)Ljava/lang/Object;",false);
                                mv.visitTypeInsn(CHECKCAST,"dcc");''')]:
        check(source.count(old)==1,"layer source anchor")
        source=source.replace(old,new)
    return source


def receipts(home,out,j):
    for who in ("ChrononTest","ChrononTwo"):
        pointer.receipt(home/who)
        (out/(j+"-"+who+"-cursor.csv")).write_bytes((home/who/"qa-pointer.csv").read_bytes())
    base.record(home,out,j,"layer")


def trial(home,out,j,port,args):
    proof=contract(home/"world")
    with Watch() as watch:
        info=prev.trial(home,out,j,port,args,lambda src:edits(src,proof["floor"]))
    receipts(home,out,j)
    (out/(j+"-proof.json")).write_text(json.dumps(proof|watch.report())+"\n",encoding="ascii",newline="\n")
    return info


if __name__=="__main__":
    pointer.agent()
    base.collect(base.args(JOBS),JOBS,sources,prev.instrument,trial)
