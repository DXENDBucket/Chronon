"""Build a private natural-terrain snapshot and replay experiment 17 in isolated servers."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import deadlines as lab

EXP = lab.ROOT/"experiments/17"
HOOK = lab.ROOT/"experiments/16/SectionHooks.java"
PREV = lab.EXP/"results/manifest.json"
PROPS = lab.PROPS.replace("minecraft\\:flat","minecraft\\:normal")+"max-tick-time=-1\n"
GENERATE = [EXP/"Generate.java",EXP/"Terrain.java"]
BENCH = [EXP/"Replay.java",EXP/"Bench.java",EXP/"Sections.java",EXP/"Terrain.java",HOOK]


def sources():
    return {p.relative_to(lab.ROOT).as_posix(): lab.digest(p) for p in
            [*GENERATE,*BENCH,Path(__file__),lab.ROOT/"tools/lab.py",lab.ROOT/"tools/deadlines.py",PREV]}


def build(tmp, generate):
    classes = tmp/"classes"
    classes.mkdir()
    cp = [lab.LIBRARIES/lab.NF.relative_to("libraries")/"neoforge-21.1.228-server.jar"]
    cp += [p for p in sorted(lab.LIBRARIES.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar"))]
    args = ["-proc:none","-encoding","UTF-8","--release","21","-d",classes,"-cp",os.pathsep.join(map(str,cp)),
            *(GENERATE if generate else BENCH)]
    argfile = tmp/"javac.args"
    argfile.write_text("\n".join('"'+str(a).replace("\\","/")+'"' for a in args),encoding="utf8")
    subprocess.run([lab.BIN/"javac","@"+str(argfile)],check=True)
    probe = tmp/"terrain.jar"
    with zipfile.ZipFile(lab.probe_jar(tmp,classes)) as src, zipfile.ZipFile(probe,"w") as jar:
        for name in src.namelist():
            data = src.read(name)
            if name.endswith(".mixins.json"):
                config = json.loads(data)
                config["mixins"] = ["Generate"] if generate else ["Replay","SectionHooks"]
                data = json.dumps(config).encode()
            jar.writestr(name,data)
    return probe,lab.manifest(classes)


def launch(work, probe, fork):
    print("Starting",fork,flush=True)
    shutil.copytree(lab.LIBRARIES,work/"libraries")
    shutil.copyfile(lab.HOST/"eula.txt",work/"eula.txt")
    (work/"server.properties").write_text(PROPS,encoding="ascii")
    (work/"mods").mkdir()
    shutil.copyfile(probe,work/"mods"/probe.name)
    log=lab.WORK/f"terrain17-{fork}.log"
    with log.open("wb") as stream:
        rc=subprocess.run([lab.BIN/"java",*lab.FLAGS,f"-Dchronon.fork={fork}","@"+lab.ARGS.as_posix(),"nogui"],
                          cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=300)
    text=log.read_text(encoding="utf8",errors="replace")
    marker="TERRAIN_OK" if fork<0 else "REPLAY_OK"
    if rc.returncode or text.count(marker)!=1 or "Failed to save" in text:
        raise RuntimeError(log)


def runtime():
    if "eula=true" not in (lab.HOST/"eula.txt").read_text().splitlines():
        raise RuntimeError("requires accepted test server")
    original=json.loads(PREV.read_text())
    java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
    if lab.manifest(lab.LIBRARIES)!=original["libraries"] or java!=original["java"]:
        raise ValueError("runtime drift")
    lab.WORK.mkdir(exist_ok=True)
    return java


def generate(folder):
    java=runtime()
    folder.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        tmp=Path(root)
        probe,classes=build(tmp,True)
        work=tmp/"instance"
        launch(work,probe,-1)
        shutil.copytree(work/"world",folder/"world")
        shutil.copyfile(work/"terrain.csv",folder/"generated.csv")
        data=dict(java=java,classes=classes,properties=PROPS,world=lab.manifest(folder/"world"),
                  terrain=lab.digest(folder/"generated.csv"))
        (folder/"seed.json").write_text(json.dumps(data,indent=2)+"\n",newline="\n")


def replay(folder,out):
    java=runtime()
    seed=json.loads((folder/"seed.json").read_text())
    if (seed["properties"]!=PROPS or java!=seed["java"] or seed["world"]!=lab.manifest(folder/"world")
            or seed["terrain"]!=lab.digest(folder/"generated.csv")):
        raise ValueError("snapshot changed")
    before=sources()
    with tempfile.TemporaryDirectory(dir=lab.WORK) as root:
        tmp=Path(root)
        probe,classes=build(tmp,False)
        out.mkdir(parents=True,exist_ok=False)
        shutil.copyfile(folder/"generated.csv",out/"generated.csv")
        meta=dict(seed=seed,flags=lab.FLAGS,classes=classes,sources=before,logical=os.cpu_count(),
                  base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip())
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        for f in range(4):
            with tempfile.TemporaryDirectory(dir=tmp) as directory:
                work=Path(directory)
                shutil.copytree(folder/"world",work/"world")
                launch(work,probe,f)
                for name in ("terrain","batches"):
                    shutil.copyfile(work/(name+".csv"),out/f"{name}{f}.csv")
        if before!=sources():
            raise ValueError("source changed")
        meta["files"]=lab.manifest(out)
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot",type=Path)
    parser.add_argument("results",type=Path,nargs="?")
    args=parser.parse_args()
    if args.results is None:
        generate(args.snapshot)
    else:
        replay(args.snapshot,args.results)
