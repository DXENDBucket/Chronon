"""One round counter and the current commit prefix describe an entire group of homogeneous output barrels."""
import argparse
import json
import tempfile
from contextlib import contextmanager
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

import endurance135_runs as old
from endurance135_runs import lab,cargo,check
from cargo133_runs import ref

EXP=lab.ROOT/"experiments/141"
JOBS={f"0A141{k}":(1024,2,5) for k in "CP"}


def sources():
    return old.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                          for p in (Path(__file__),EXP/"Sink141.java",EXP/"Borrow141.java")}


def bench(config,arm,borrow=True):
    return ref.replace(cargo.bench(config,"C"),[
        ("static final boolean RECYCLE=true;",f"""static final boolean RECYCLE=true;
    static final boolean PACKED={str(arm=='C').lower()},BORROW={str(borrow).lower()};"""),
        ("long approval=System.nanoTime()-stamp;","Sink141.admit(PACKED); long approval=System.nanoTime()-stamp;"),
        ("Prefix118.reset();","Prefix118.reset(); Sink141.begin();"),
        ("attempts++;", """if (attempts==0 || attempts==live/2 || attempts==live-1) {
            int previous=step/8-2;
            Sink141.inspect(attempts,previous);
            if (attempts>0) Sink141.inspect(attempts-1,previous+1);
            if (attempts+1<live) Sink141.inspect(attempts+1,previous);
        }
        if (BORROW) Borrow141.before();
        attempts++;"""),
        ('"finish order");','''"finish order");
        if (made==1 || made==live) Sink141.inspect(made-1,step/8-1);
        if (BORROW) Borrow141.after();'''),
        ("avoided,cycled\\n","avoided,cycled,products,exports,items,retired,checks\\n"),
        ("Phase103.repeats,cycled}","Phase103.repeats,cycled,Sink141.products,Sink141.exports,Sink141.items,Sink141.retired,Sink141.checks}"),
        ("Writes107.finish();","if (BORROW) Borrow141.finish(); Writes107.finish();")])


BARREL="""
    @Inject(method="getItems",at=@At("HEAD"))
    private void read141(CallbackInfoReturnable<NonNullList<ItemStack>> ci) {
        if (items instanceof Tracked56 t) Sink141.expose(t);
    }
    @Inject(method={"setItems","loadAdditional"},at=@At("HEAD"),require=2)
    private void replace141(CallbackInfo ci) {
        if (items instanceof Tracked56 t) Sink141.expose(t);
    }
"""
PRESS="""
    @Redirect(method="advance",at=@At(value="INVOKE",
        target="Lnet/minecraft/world/level/block/entity/BarrelBlockEntity;getItem(I)Lnet/minecraft/world/item/ItemStack;"),
        require=1,allow=1)
    private ItemStack read141(BarrelBlockEntity b,int slot) { return Sink141.read(b,slot); }

    @Redirect(method="advance",at=@At(value="NEW",target="net/minecraft/world/item/ItemStack"),require=1,allow=1)
    private ItemStack create141(net.minecraft.world.level.ItemLike item,int count) {
        return Sink141.make(item,count);
    }
"""


def build(tmp,a,code):
    jar=ref.jar
    def adapt(folder,mod,java,hooks):
        path=folder/"projection"
        path.mkdir()
        rules={
            "Slots118.java":[
                ("    @Shadow private NonNullList<ItemStack> items;","    @Shadow private NonNullList<ItemStack> items;\n"+BARREL),
                ("t.encoding=true;","if (Sink141.save(t,tag,lookup)) return tag;\n        t.encoding=true;"),
                ("abstract class Room118 {","abstract class Room118 {\n"+PRESS),
                ("Prefix118.put(barrel,slot,stack);","Sink141.put(barrel,slot,stack);"),
                ("int start=Prefix118.first(b);","""if (Sink141.active()) {
            int slot=Sink141.first(b);
            if (slot!=-2) { ci.setReturnValue(slot); return; }
        }
        int start=Prefix118.first(b);""")],
            "Epoch67.java":[("Flow83.clear(); world=null;","Sink141.release(); Flow83.clear(); world=null;")],
            "Tracked56.java":[("private int mask,full;","private int mask,full;\n    public int lane=-1;"),
                             ("public int mask() { return mask; }","public int mask() { Sink141.expose(this); return mask; }")]
        }
        check(len([s for s in java if s.name in rules])==3,"sites")
        files=[ref.generated(path,s,rules[s.name]) if s.name in rules else s for s in java]
        return jar(folder,mod,[*files,EXP/"Borrow141.java",EXP/"Sink141.java"],hooks)
    with patch.object(ref,"jar",adapt):
        return cargo.build(tmp,a,code)


def collect(out,jobs,source,gen,compiler=build,capture="boundary"):
    base=cargo.direct.base
    execute=base.execute
    dest=out.parent/capture
    dest.mkdir(parents=True,exist_ok=False)
    def run(tmp,source,a,probe,job,config,folder):
        @contextmanager
        def archive(**kwargs):
            with tempfile.TemporaryDirectory(**kwargs) as path:
                yield path
                if capture=="boundary":
                    (dest/(job+".dat")).write_bytes((Path(path)/"boundary.dat").read_bytes())
                else:
                    cells=old.nbt.region((Path(path)/"world/region/r.0.0.mca").read_bytes())
                    for i in old.SLOTS:
                        (dest/f"{job}-{i}.bin").write_bytes(cells[i])
        with patch.object(base,"tempfile",SimpleNamespace(TemporaryDirectory=archive)):
            return execute(tmp,source,a,probe,job,config,folder)
    with patch.object(base,"execute",run):
        cargo.collect(out,jobs,source,gen,compiler)
    manifest=out/"manifest.json"
    meta=json.loads(manifest.read_text())
    meta[capture]=lab.manifest(dest)
    manifest.write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    collect(parser.parse_args().output,JOBS,sources,bench)
