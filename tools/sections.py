"""Experiment 16. Reuse the save clocks, world checks and workload of experiment 15."""
import argparse
import gzip
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

import deadlines as lab
import layout
import saves

EXP = lab.ROOT / "experiments/16"
EXTRA = [EXP / name for name in ("Sections.java", "SectionHooks.java", "SectionReplay.java")]
# Each pair sees the same machine replay, barrel layout and order. Alternate which runs first.
ORDER = [(0,"DIRECT"),(0,"REUSE"),(1,"REUSE"),(1,"DIRECT"),(2,"DIRECT"),(2,"REUSE")]
PREV = saves.EXP / "ticks/manifest.json"


def sources():
    return {**saves.sources(), **{p.relative_to(lab.ROOT).as_posix():lab.digest(p)
            for p in [*EXTRA, PREV, Path(__file__)]}}


def build(tmp):
    src = saves.EXP / "Save15.java"
    text = src.read_text(encoding="utf8")
    edits = [
        ("{{1,3,12},{12,3,1},{3,12,1}", "{{1,3,12},{12,1,3},{3,12,1}"),
        ("static void export() throws IOException {", "static void export() throws IOException {\n        Sections.export();"),
        ('System.out.println("RELOAD_OK', 'SectionReplay.run(level);\n            System.out.println("RELOAD_OK')]
    for old,new in edits:
        if text.count(old)!=1:
            raise ValueError(old)
        text = text.replace(old,new)
    variant = tmp / src.name
    variant.write_text(text,encoding="utf8",newline="\n")
    old_extra,old_mixins = saves.EXTRA,saves.MIXINS
    try:
        saves.EXTRA = [old_extra[0],variant,*EXTRA]
        saves.MIXINS = [*old_mixins,"SectionHooks"]
        return saves.build(tmp)
    finally:
        saves.EXTRA,saves.MIXINS = old_extra,old_mixins


def start(work, f, mode, reload):
    old = lab.FLAGS
    try:
        lab.FLAGS = [*old,"-Dchronon.mode="+mode]
        return saves.start(work,f,reload)
    finally:
        lab.FLAGS = old


def launch(out, f, mode, probe, ref):
    print(f, mode, flush=True)
    folder = out / f"{f}-{mode}"
    folder.mkdir()
    with tempfile.TemporaryDirectory(dir=lab.WORK, prefix="section16-") as temp:
        work = Path(temp)
        shutil.copytree(lab.LIBRARIES, work / "libraries")
        shutil.copyfile(lab.HOST / "eula.txt", work / "eula.txt")
        (work / "mods").mkdir()
        for jar in (lab.JAR,probe):
            shutil.copyfile(jar, work / "mods" / jar.name)
        with zipfile.ZipFile(lab.SNAPSHOT) as snapshot:
            snapshot.extractall(work / "world")
        (work / "words.txt").write_text("\n".join(lab.words()))
        (work / "plan.txt").write_text("\n".join(",".join(map(str, row)) for row in lab.plan(f)))
        init = start(work,f,mode,False)
        raw = (work / "ticks.csv").read_bytes()
        lab.validate(raw,f,ref)
        (folder / "server.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
        for name in ("events","writes","sections"):
            shutil.copyfile(work/(name+".csv"), folder/(name+".csv"))
        sha = lab.digest(work / "checkpoint/level.dat")
        game = start(work,f,mode,True)
        shutil.copyfile(work/"local.csv",folder/"local.csv")
        return dict(init_bytes=init, reload_game_time=game, checked_barrels=36, level_sha256=sha)


def run(out,pilot):
    if json.loads(PREV.read_text())["sources"] != saves.sources():
        raise ValueError("experiment 15 drift")
    if "eula=true" not in (lab.HOST/"eula.txt").read_text().splitlines():
        raise RuntimeError("requires accepted test server")
    original=json.loads((lab.EXP / "results/manifest.json").read_text())
    java=subprocess.check_output([lab.BIN/"java","-version"],stderr=subprocess.STDOUT,text=True)
    if lab.manifest(lab.LIBRARIES) != original["libraries"] or java != original["java"]:
        raise ValueError("runtime drift")
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp=Path(temp)
        before=sources()
        classes,probe=build(tmp)
        ref=lab.reference(gzip.decompress(layout.REF.read_bytes()))
        out.mkdir(parents=True,exist_ok=False)
        meta=dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                  sources=before,classes=lab.manifest(classes),probe=lab.digest(probe),flags=lab.FLAGS,
                  properties=lab.PROPS,java=java,logical=os.cpu_count(),order=ORDER[1:2] if pilot else ORDER)
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"],text=True).splitlines()
        meta["checks"]={f"{f}-{mode}":launch(out,f,mode,probe,ref) for f,mode in meta["order"]}
        if before!=sources():
            raise ValueError("source changes during run")
        meta["files"]={p.relative_to(out).as_posix():lab.digest(p) for p in sorted(out.glob("*/*"))}
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    parser.add_argument("--pilot",action="store_true")
    args=parser.parse_args()
    run(args.out,args.pilot)
