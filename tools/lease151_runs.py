"""A third independently compiled provider can touch either native input, between A and B."""
import argparse
import re
import shutil
import subprocess
import time
from pathlib import Path
from unittest.mock import patch
import overlay146_runs as overlay
from overlay146_runs import old,b,lab,check,ref
from shared139_runs import v,PROPS,JOBS,BASE

EXP=lab.ROOT/"experiments/151"


def sources():
    return overlay.sources()|{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
                            for p in (Path(__file__),EXP/"Relay.java",EXP/"Lease.java.inc")}


def build(root):
    original=overlay.BASE
    def bind(folder):
        path=old.EXP/"Shared.java.inc"
        text=path.read_text(encoding="utf8")
        text=ref.replace(text,[
            ("    private long last;",(EXP/"Lease.java.inc").read_text(encoding="utf8")+"\n    private long last;"),
            ("        pair=new Pair[]", "        lookups=loads=reads=rechecks=0;\n        pair=new Pair[]"),
            ("        Probe.active=null;",'''        System.out.println("SH acquire="+lookups+"/"+loads+"/"+rechecks+"/"+reads);
        Probe.active=null;'''),
            ("        private final Object[] barrels=new Object[4];","        private final Object[] barrels;"),
            ("            this.index=index;",'''            this.index=index;
            if (policy.equals("C") && bound[index]!=null) {
                barrels=bound[index];
                word=saved[index];
                published=(word>>>16)&255;
                return;
            }
            barrels=new Object[4];'''),
            ("                barrels[i]=barrel(","                lookups++;\n                barrels[i]=barrel("),
            ("                int n=physical(i);","                loads++;\n                int n=physical(i);"),
            ("if (pair==null || pair[index]!=this)","if (lending || pair==null || pair[index]!=this)"),
            ("private int physical(int i) { return count(","private int physical(int i) { reads++; return count("),
            ('            event("E"+writes);','''            if (policy.equals("C")) {
                bound[index]=barrels;
                saved[index]=word;
            }
            event("E"+writes);'''),
            ('if (policy.equals("C")) commitList','if (!policy.equals("U")) commitList'),
            ('else if (policy.equals("P")) publish();\n            else if (policy.equals("C")) notifyNow',
             'else if (!policy.equals("U")) notifyNow')])
        path.write_text(text,encoding="utf8",newline="\n")
        return original(folder)

    with patch.object(overlay,"BASE",bind):
        # Keep the unmodified 139 build entry for the inner call.
        jars,host,mods=overlay.build(root)
    classes=root/"bridge"
    subprocess.run([lab.BIN/"javac","-proc:none","--release","21","-encoding","UTF-8",
                    "-d",classes,"-cp",host,EXP/"Relay.java"],check=True)
    module=root/"anchor.jar"
    b.jar(module,classes,{"META-INF/services/chronon.host.TickModule":b"bridge.Relay\n"})
    return jars,host,[mods[0],module,mods[1]]


def server(root,built,job,source,out):
    jars,host,mods=built
    work=root/job
    (work/"mods").mkdir(parents=True)
    hook=job not in ("seed","inspect")
    if hook:
        for mod in mods:
            dst=work/"mods"/mod.name
            shutil.copyfile(mod,dst)
            check(lab.digest(mod)==lab.digest(dst),"provider")
    world=work/"world"
    if source:
        shutil.copytree(source,world)
        check(v.digest(source)==v.digest(world),"snapshot")
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(PROPS,encoding="ascii")
    log=lab.WORK/f"lease151-{root.name}-{job}.log"
    argv=["-Dpolicy="+job[0],*b.flags(jars,host,hook)]
    (work/"args.txt").write_text("\n".join('"'+x.replace("\\","/")+'"' for x in argv),encoding="utf8")
    print("Launching",job,flush=True)
    with log.open("wb") as stream, subprocess.Popen([lab.BIN/"java","@args.txt"],cwd=work,
            stdin=subprocess.PIPE,stdout=stream,stderr=subprocess.STDOUT,text=True,encoding="ascii") as p:
        def read():
            return log.read_text(encoding="utf8",errors="replace")

        def wait(marker,limit=45):
            end=time.monotonic()+limit
            while marker not in read():
                if p.poll() is not None or time.monotonic()>end:
                    raise RuntimeError(f"{job} missing {marker} in {log.name}")
                time.sleep(.1)

        def send(*commands):
            print(*commands,sep="\n",file=p.stdin,flush=True)

        def sync(label,*commands):
            send(*commands,"say BARRIER_"+label)
            wait("BARRIER_"+label)

        try:
            wait("Done (",150)
            if hook:
                wait("CHRONON installed=3")
            sync("freeze","tick freeze")
            if job=="seed":
                sync("placed",*old.fixture())
            elif hook:
                sync("arm","chronon_arm")
                wait("SH arm=",5)
                end=7 if job.endswith("cut") else 18
                start=7 if job.endswith("resume") else 0
                send(f"tick step {end-start}")
                wait(f"SH done={end} ",15)
            else:
                sync("inspect","data get storage chronon:shared phase","data get block 9 4 4 OutputSignal")
            sync("saved","save-all flush")
            old.snapshot(world,out,job+"-flush")
            send("stop")
            check(p.wait(timeout=90)==0,"server exit")
        finally:
            if p.poll() is None:
                p.kill()
    text=read()
    check("All dimensions are saved" in text and all(s not in text for s in
        ("/ERROR]","Failed to save","Unknown or incomplete command","neoforged.","ModLauncher","Fabric Loader")),
        "log "+job)
    old.snapshot(world,out,job)
    lines=re.findall(r"(?:CHRONON |SH |BARRIER_)[^\r\n]*",text)
    (out/(job+".txt")).write_text("\n".join(lines)+"\n",encoding="ascii",newline="\n")
    return world


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output",type=Path)
    with patch.multiple(old.d,build=build,sources=sources,server=server,JOBS=JOBS,BASE=BASE):
        old.d.run(parser.parse_args().output)
