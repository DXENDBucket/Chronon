"""Build the standalone Stone Line mod, inject lab-only mutants and replay a persisted production line."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import lab

EXP=lab.ROOT/"experiments/48"
APP=lab.ROOT/"examples/line-mod/src/main"
SOURCE=APP/"java/example/line/StonePress.java"
TEST=EXP/"LineLab.java"
ACTIONS=EXP/"actions.csv"
REF=lab.ROOT/"experiments/01/results"
SNAP=REF/"snapshot.zip"
VARS=("reference","wake","double","early","slot")
PLAN=(("continuous","reference",1,64),("seed","reference",1,36),
      ("resumed","reference",37,64),("wake","wake",37,37),
      ("double","double",37,38),("early","early",37,37),
      ("slot","slot",37,38),("idle-wake","wake",37,37),("idle-double","double",37,38),
      ("idle-early","early",37,37),("idle-slot","slot",37,38))


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def sources():
    files=[p for p in APP.rglob("*") if p.is_file()]
    return {p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in sorted([*files,Path(__file__),Path(lab.__file__),TEST,ACTIONS,SNAP,REF/"capacity/environment.json"])}


def variant(mode):
    text=SOURCE.read_text(encoding="utf8")
    check(mode in VARS,"variant")
    def change(old,new):
        nonlocal text
        check(text.count(old)==1,"mutation target")
        text=text.replace(old,new)
    if mode=="wake":
        change("private int progress;","private int progress;\n        private boolean asleep;")
        change("if (!level.hasNeighborSignal(pos) || !plain(input.get(0), Items.COBBLESTONE)) return;",
               """if (!level.hasNeighborSignal(pos)) { asleep=true; return; }
            if (!plain(input.get(0), Items.COBBLESTONE)) return;
            boolean wake=asleep;
            asleep=false;
            if (wake && progress>0) return;""")
    if mode=="double":
        change("int count = barrel.getItem(slot).getCount() + 1;",
               "int count = barrel.getItem(slot).getCount() + 2;")
    if mode=="early":
        change("private int progress;","private int progress;\n        private boolean resumed;")
        change('progress = tag.getInt("Work");','progress = tag.getInt("Work");\n            resumed=true;')
        change("if (progress < 8) return;","if (resumed && progress == 7) progress++;\n            if (progress < 8) return;")
    if mode=="slot":
        change("for (int i = 0; i < barrel.getContainerSize(); i++)",
               "for (int i = barrel.getContainerSize() - 1; i >= 0; i--)")
    return text


def compile_jar(folder,mode,extra=None):
    folder.mkdir()
    classes=folder/"classes"
    classes.mkdir()
    cp=[lab.WORK/lab.NF/"neoforge-21.1.228-server.jar"]
    cp.extend(p for p in sorted(lab.LIB.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar")))
    if extra:
        cp.append(extra)
        src=TEST
    else:
        src=folder/"StonePress.java"
        src.write_text(variant(mode),encoding="utf8",newline="\n")
    args=["-proc:none","-encoding","UTF-8","--release","21","-d",classes,"-classpath",
          os.pathsep.join(p.as_posix() for p in cp),src]
    argfile=folder/"javac.args"
    argfile.write_text("\n".join('"'+str(a).replace("\\","/")+'"' for a in args),encoding="utf8")
    subprocess.run([lab.BIN/"javac","@"+str(argfile)],check=True)
    if extra:
        (classes/"META-INF").mkdir()
        (classes/"META-INF/neoforge.mods.toml").write_text('''modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"
[[mods]]
modId="line_probe"
version="0.1.0"
displayName="Production line laboratory"
[[dependencies.line_probe]]
modId="stone_line"
type="required"
versionRange="[0.1.0,)"
ordering="AFTER"
side="BOTH"
''',newline="\n")
    else:
        shutil.copytree(APP/"resources",classes,dirs_exist_ok=True)
    jar=folder/("line-probe.jar" if extra else "stone-line.jar")
    with zipfile.ZipFile(jar,"w") as z:
        for name in lab.manifest(classes):
            z.writestr(zipfile.ZipInfo(name),(classes/name).read_bytes())
    return jar


def execute(work,jar,probe,seed,start,end,label,output):
    print("Starting",label,start,end,flush=True)
    shutil.copytree(lab.LIB,work/"libraries")
    (work/"mods").mkdir()
    for mod in (jar,probe):
        shutil.copyfile(mod,work/"mods"/mod.name)
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(lab.PROPS,encoding="ascii")
    if label.startswith("idle-"):
        # Delete the only command in the 37..38 prefix, leaving the same prehistory.
        lines=ACTIONS.read_text().splitlines()
        (work/"actions.csv").write_text("\n".join(x for x in lines if x!="37,solo,on")+"\n",newline="\n")
    else:
        shutil.copyfile(ACTIONS,work/"actions.csv")
    with zipfile.ZipFile(seed) as z:
        z.extractall(work/"world")
    log=lab.WORK/f"line48-{label}.log"
    args=[lab.BIN/"java",*lab.FLAGS,f"-Dline.first={start}",f"-Dline.last={end}","@"+lab.ARGS.as_posix(),"nogui"]
    with log.open("wb") as stream:
        rc=subprocess.run(args,cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=180)
    text=log.read_text(encoding="utf8",errors="replace")
    check(not rc.returncode and text.count(f"LINE48_OK {start} {end}")==1 and "All dimensions are saved" in text
          and "Failed to save" not in text and "Could not save data" not in text
          and "Failed to store chunk" not in text and "/ERROR]" not in text,str(log))
    shutil.copyfile(work/"line.csv",output/(label+".csv"))


def world_zip(world,path):
    with zipfile.ZipFile(path,"x",compression=zipfile.ZIP_DEFLATED) as z:
        for file in sorted(world.rglob("*")):
            if file.is_file() and file.name!="session.lock":
                z.write(file,file.relative_to(world).as_posix())


def run(out):
    check("eula=true" in (lab.HOST/"eula.txt").read_text().splitlines(),"existing EULA acceptance required")
    check(lab.manifest(lab.LIB)==json.loads((REF/"capacity/environment.json").read_text())["libraries"],"libraries")
    out.mkdir(exist_ok=False,parents=True)
    meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
              java=subprocess.check_output([lab.BIN/"java","-version"],text=True,stderr=subprocess.STDOUT),
              flags=lab.FLAGS,properties=lab.PROPS,plan=PLAN,sources=sources(),
              variants={k:hashlib.sha256(variant(k).encode()).hexdigest() for k in VARS})
    with tempfile.TemporaryDirectory(dir=lab.WORK) as tmp:
        base=Path(tmp)
        jars={k:compile_jar(base/k,k) for k in VARS}
        probe=compile_jar(base/"probe","probe",jars["reference"])
        meta["jars"]={k:lab.digest(p) for k,p in dict(jars,probe=probe).items()}
        seed=out/"checkpoint.zip"
        meta["input"]={}
        for label,k,start,end in PLAN:
            with tempfile.TemporaryDirectory(dir=base) as root:
                work=Path(root)
                src=SNAP if start==1 else seed
                meta["input"][label]=lab.digest(src)
                execute(work,jars[k],probe,src,start,end,label,out)
                if label=="seed":
                    world_zip(work/"world",seed)
                    meta["checkpoint"]=lab.digest(seed)
        check(meta["sources"]==sources(),"driver drift")
    meta["files"]=lab.manifest(out)
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",encoding="utf8",newline="\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("output",type=Path)
    p.add_argument("--build-only",action="store_true",help="Build only the ordinary content jar")
    args=p.parse_args()
    if args.build_only:
        print(compile_jar(args.output,"reference"))
    else:
        run(args.output)
