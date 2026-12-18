"""Cold restart a three-provider world from the selected two-word inventory generation."""
import argparse
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch

import checkpoint162 as codec
import lease151_runs as old
from lease151_runs import b,v,lab,check,ref,PROPS

EXP=lab.ROOT/"experiments/162"
JOBS=["seed","Cwhole","Ccut","Cnext","Cseven","Ceight","Ccontrol","inspect"]
BASE=dict(Cwhole="seed",Ccut="seed",Cnext="Ccut",Cseven="Ccut",Ceight="Cnext",
          Ccontrol="Cnext",inspect="Ceight")
FAULTS=("body","staged","pointer","selected")


def sources():
    return old.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
        for p in (Path(__file__),Path(codec.__file__))}


def build(root):
    # Hold the first game tick until chronon_arm, including the two pending comparator ticks.
    layout=root/"boot"
    host=layout/"host"
    host.mkdir(parents=True)
    inputs=b.EXP/"host"
    shutil.copyfile(inputs/"TickModule.java",host/"TickModule.java")
    ref.generated(host,inputs/"Agent.java",[
        ("                    public void visitInsn(int opcode) {",'''                    public void visitCode() {
                        super.visitCode();
                        super.visitVarInsn(Opcodes.ALOAD,0);
                        super.visitMethodInsn(Opcodes.INVOKESTATIC,"chronon/host/Agent","pause",
                                              "(Ljava/lang/Object;)V",false);
                    }
                    public void visitInsn(int opcode) {'''),
        ("    public static void tick(Object server) {",'''    public static void pause(Object server) {
        if (world==null) World.pause(server);
    }

    public static void tick(Object server) {''')])
    ref.generated(host,inputs/"World.java",[
        ("    World(Object server) {",'''    static void pause(Object server) {
        try {
            call(method("setFrozen",boolean.class),call(method("tickRateManager"),server),true);
        } catch (ReflectiveOperationException e) { throw new IllegalStateException(e); }
    }

    World(Object server) {''')])
    for file in old.old.EXP.glob("*.java"):
        shutil.copyfile(file,layout/file.name)
    ref.generated(layout,old.old.EXP/"Shared.java.inc",[
        ("        pair=null;",'''        System.out.println("SH packed="+step+"/"+saved[0]+"/"+saved[1]);
        pair=null;''')])
    with patch.multiple(b,EXP=layout,METHODS=b.METHODS|{"TickRateManager":["runsNormally()","setFrozen(boolean)"]}), \
         patch.object(old.old,"EXP",layout):
        return old.build(root)


def base_hash(world):
    # Bind every other file, the region header and all other sector contents. Exclude
    # exactly the two pieces recovered from the packet, so the original items are dispensable.
    files={}
    for f in sorted(world.rglob("*")):
        if not f.is_file(): continue
        name=f.relative_to(world).as_posix()
        if name=="data/command_storage_chronon.dat": continue
        if name=="region/r.0.0.mca":
            data=f.read_bytes()
            p,n,_=codec.nbt.location(data,0)
            check(p>=8192 and n>0 and p+n*4096<=len(data),"anchor")
            files[name]=codec.digest(data[:p]+data[p+n*4096:]).hex()
        else:
            files[name]=lab.digest(f)
    return codec.digest(repr(sorted(files.items())).encode())


def transfer(root,out,job,source):
    expected=7 if job=="Cseven" else 8
    folder=root/("store-"+job)
    folder.mkdir()
    codec.publish(folder,(out/"Ccut.pack").read_bytes(),0)
    fault="pointer" if expected==7 else "selected"
    crash(folder,out,fault)
    selected=codec.current(folder)
    step,record,storage,_=codec.restore(selected,base_hash(source))
    check(step==expected,"selection")
    result=root/("restore-"+job)
    shutil.copytree(source,result)
    region=result/"region/r.0.0.mca"
    # Erase the target in the isolated copy before reconstructing it. Only the header and
    # unrelated slots come from the base, and the storage record is replaced in full.
    data=region.read_bytes()
    p,n,_=codec.nbt.location(data,0)
    empty=b"\0\0\0\x02\x02\0".ljust(4096*n,b"\0")
    region.write_bytes(codec.replace_zero(data[:p]+empty+data[p+4096*n:],record))
    (result/"data/command_storage_chronon.dat").write_bytes(storage)
    check(base_hash(source)==base_hash(result),"world remainder")
    old.old.snapshot(result,out,job+"-boot")
    return result


def crash(folder,out,fault):
    p=subprocess.run([sys.executable,"-S","-X","utf8",codec.__file__,folder,out/"Cnext.pack",fault],timeout=30)
    check(p.returncode==71+FAULTS.index(fault),"exit stage")
    return p.returncode


def faults(root,out):
    rows=[]
    for fault in FAULTS:
        store=root/("fault-"+fault)
        store.mkdir()
        codec.publish(store,(out/"Ccut.pack").read_bytes(),0)
        rc=crash(store,out,fault)
        state=codec.current(store)
        selected=codec.restore(state)[0]
        check(selected==(8 if fault=="selected" else 7),"torn selection")
        if selected==7: codec.publish(store,(out/"Cnext.pack").read_bytes(),7)
        try:
            codec.publish(store,(out/"Ccut.pack").read_bytes(),0)
        except ValueError as error:
            check(str(error)=="stale","other failure")
        else:
            raise AssertionError("late completion")
        check(codec.current(store)==(out/"Cnext.pack").read_bytes(),"publish")
        rows.append(f"{fault},{rc},{selected},{codec.digest(state).hex()},8")
    (out/"crash.txt").write_text("\n".join(rows)+"\n",encoding="ascii",newline="\n")


def server(root,built,job,source,out):
    if job in ("seed","inspect"):
        return old.server(root,built,job,source,out)
    if job in ("Cseven","Ceight"):
        source=transfer(root,out,job,source)
    jars,host,mods=built
    work=root/job
    (work/"mods").mkdir(parents=True)
    for mod in mods:
        target=work/"mods"/mod.name
        shutil.copyfile(mod,target)
        check(lab.digest(mod)==lab.digest(target),"mod")
    world=work/"world"
    shutil.copytree(source,world)
    check(v.digest(source)==v.digest(world),"snapshot")
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(PROPS,encoding="ascii")
    argv=["-Dpolicy=C",*b.flags(jars,host,True)]
    (work/"args.txt").write_text("\n".join('"'+s.replace("\\","/")+'"' for s in argv),encoding="utf8")
    log=lab.WORK/("cold162-"+job+".log")
    start={"Cnext":7,"Cseven":7,"Ceight":8,"Ccontrol":8}.get(job,0)
    end={"Ccut":7,"Cnext":8}.get(job,18)
    print("Launching",job,start,end,flush=True)
    def read():
        return log.read_text(encoding="utf8",errors="replace")
    with log.open("wb") as stream, subprocess.Popen([lab.BIN/"java","@args.txt"],cwd=work,
            stdin=subprocess.PIPE,stdout=stream,stderr=subprocess.STDOUT,text=True,encoding="ascii") as p:
        def await_line(marker,limit=30):
            until=time.monotonic()+limit
            while marker not in read():
                if p.poll() is not None or time.monotonic()>until:
                    raise RuntimeError(f"{log.name} missing {marker}")
                time.sleep(.1)
        def send(*commands):
            print(*commands,sep="\n",file=p.stdin,flush=True)
        try:
            await_line("CHRONON installed=3",150)
            send("tick freeze","say BARRIER_freeze","chronon_arm","say BARRIER_arm")
            await_line("BARRIER_arm")
            await_line(f"SH arm={start} ",5)
            send(f"tick step {end-start}")
            await_line(f"SH done={end} ")
            send("save-all flush","say BARRIER_saved")
            await_line("BARRIER_saved",60)
            old.old.snapshot(world,out,job+"-flush")
            send("stop")
            check(p.wait(timeout=90)==0,"stop")
        finally:
            if p.poll() is None: p.kill()
    text=read()
    check("All dimensions are saved" in text and not any(s in text for s in
          ("/ERROR]","Failed to save","Unknown or incomplete command","neoforged.","Fabric Loader")),"log")
    lines=re.findall(r"(?:CHRONON |SH |BARRIER_)[^\r\n]*",text)
    (out/(job+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    old.old.snapshot(world,out,job)
    if job in ("Ccut","Cnext"):
        line,=[l for l in lines if l.startswith(f"SH packed={end}/")]
        words=tuple(map(int,line.split("/")[1:]))
        packet=codec.freeze((out/(job+".bin")).read_bytes(),(out/(job+".dat")).read_bytes(),end,words,base_hash(world))
        (out/(job+".pack")).write_bytes(packet)
        if job=="Cnext": faults(root,out)
    return world


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(old.old.d,build=build,sources=sources,server=server,JOBS=JOBS,BASE=BASE):
        old.old.d.run(parser.parse_args().output)
