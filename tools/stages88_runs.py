"""Specialize the nonempty source path and inspect intermediate container states."""
import argparse
import hashlib
from pathlib import Path
import tempfile

import chain84_runs as d
from chain84_runs import lab,ref,check,flow,FAST
from flow83_runs import base,c

EXP=lab.ROOT/"experiments/88"
JAVA=EXP/"Extract88.java"
JOBS=["ref88","pull88","late88"]
PULL=EXP.parent/"65/Pull65.java"


def sources():
    return d.sources() | {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (JAVA,PULL,Path(__file__))}


def observer():
    return ref.replace(flow.OBS.read_text(encoding="utf8"),[
        ("Flow83.reset();","Flow83.reset(); Fast65.enabled=true;"),
        ("pipe,raw\\n","pipe,raw,via,trace\\n"),
        ("static boolean collecting","static long trace;\n    static boolean collecting"),
        ("if (H.equals(p)) {","""if (!notify && (H.equals(p) || U.equals(p))) {
            var up = (BarrelBlockEntity) observedWorld.getBlockEntity(U);
            var h = (HopperBlockEntity) observedWorld.getBlockEntity(H);
            int view = (H.equals(p) ? 1000 : 2000)
                    + 100 * plainCount(up,Items.COBBLESTONE)
                    + 10 * plainCount(h,Items.COBBLESTONE) + ((Cool65)h).chronon$cool();
            trace = Math.addExact(Math.multiplyExact(trace,10000L),view);
        }
        if (H.equals(p)) {"""),
        ("source.setItem(0, new ItemStack","source.setItem(t==40 ? 26 : 0, new ItemStack"),
        ("f = Flow83.approve(w, new BlockPos[]{P}, 1);","""f = Flow83.approve(w, new BlockPos[]{P}, 1);
            Fast65.bind(w,H,hopper);"""),
        ("collecting = true;", """trace=0;
        Extract88.hits=0;
        if (t==48) {
            var source=(BarrelBlockEntity)w.getBlockEntity(U);
            var rest=source.removeItem(26,2);
            if (rest.getCount()!=2) throw new AssertionError("slot transition");
            source.setItem(0,rest);
        }
        collecting = true;"""),
        ("Flow83.pushed, Flow83.pulled})","Flow83.pushed, Flow83.pulled, Extract88.hits})"),
        ("csv.append('\\n');","csv.append(',').append(trace).append('\\n');")])


def code(job):
    hook=PULL.read_text(encoding="utf8")
    source=JAVA.read_text(encoding="utf8")
    if job!="ref88":
        hook=ref.replace(hook,[("if (Fast65.empty", """if (research.line.Extract88.pull(w,hopper)) ci.setReturnValue(true);
        else if (Fast65.empty""")])
    if job=="late88":
        source=ref.replace(source,[("b.setChanged();\n        h.setItem(0, item);",
                                   "h.setItem(0, item);\n        b.setChanged();")])
    token=ref.replace(flow.FLOW.read_text(encoding="utf8"),[("public static boolean commit","""static boolean matches(Level w,HopperBlockEntity h,BarrelBlockEntity b) {
        return token!=null && world==w && Epoch67.live()
            && ((Pass67)h).chronon$epoch()==token && ((Pass67)b).chronon$epoch()==token;
    }

    public static boolean commit""")])
    return {"Pull65.java":hook,"Extract88.java":source,"Flow83.java":token,
            "Fast65.java":FAST.generated()["Fast65.java"]}


def hashes():
    data={j+k:v for j in JOBS for k,v in code(j).items()}
    data.update(observer=observer(),epoch=flow.generated())
    return {k:hashlib.sha256(v.encode()).hexdigest() for k,v in data.items()}


def core(folder,job):
    java=[p for p in FAST.CORE if p not in flow.e.CORE and p!=PULL]
    java.extend(p for p in flow.core(folder,True) if p!=flow.FLOW)
    for name,src in code(job).items():
        path=folder/name
        path.write_text(src,encoding="utf8",newline="\n")
        java.append(path)
    return java


def run(out):
    meta=base.config(JOBS)
    del meta["plans"]
    meta.update(sources=sources(),generated=hashes())
    out.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        a=ref.build(tmp,"A")
        meta["jars"]={"A":lab.digest(a)}
        for job in JOBS:
            folder=tmp/job
            folder.mkdir()
            spy=folder/"Spy60.java"
            spy.write_text(c.SPY[0].read_text(encoding="utf8").replace("Observer60","Observer83"),
                           encoding="utf8",newline="\n")
            src=folder/"Observer83.java"
            src.write_text(observer(),encoding="utf8",newline="\n")
            hooks=[x for x in FAST.MIXINS if x not in ("Tick49","Level49")]
            probe=ref.jar(folder,a,[spy,src,flow.COOL,*core(folder,job)],["Spy60","Cool65",*hooks])
            meta["jars"][job]=lab.digest(probe)
            with tempfile.TemporaryDirectory(dir=tmp) as work:
                ref.h.execute(Path(work),a,probe,ref.h.SNAP,1,3,job,out)
    base.finish(meta,out)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    run(parser.parse_args().output)
