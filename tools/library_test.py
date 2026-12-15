"""Run the separate NeoForge consumer against a fresh copy of the reference world."""
import argparse
import gzip
import json
import platform
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from lab import ROOT, HOST, WORK, LIB, BIN, FLAGS, ARGS, PROPS, digest, manifest

MOD = ROOT/"chronon-library/build/libs/chronon-neoforge-1.21.1-0.1.0-alpha.5.jar"
WORLD = ROOT/"experiments/01/results/snapshot.zip"


def run(out, pair, libraries, probe, press, density, batch):
    print("Starting isolated consumer",pair,flush=True)
    with tempfile.TemporaryDirectory(dir=WORK,prefix="consumer-") as tmp:
        instance=Path(tmp)
        shutil.copytree(libraries,instance/"libraries")
        shutil.copyfile(HOST/"eula.txt",instance/"eula.txt")
        (instance/"server.properties").write_text(PROPS,encoding="ascii")
        (instance/"mods").mkdir()
        for jar in (MOD,probe):
            shutil.copyfile(jar,instance/"mods"/jar.name)
        with zipfile.ZipFile(WORLD) as z:
            z.extractall(instance/"world")
        log=WORK/f"consumer-{pair}.log"
        prop="pressProbe" if press else "probe"
        cmd=[str(BIN/"java"),*FLAGS,f"-Dchronon.{prop}={pair}","@"+ARGS.as_posix(),"nogui"]
        if density:
            cmd.insert(1,"-Dchronon.density=true")
        if batch:
            cmd.insert(1,"-Dchronon.batchInputs=true")
        with log.open("wb") as f:
            result=subprocess.run(cmd,cwd=instance,stdout=f,stderr=subprocess.STDOUT,
                                  stdin=subprocess.DEVNULL,timeout=300)
        text=log.read_text(encoding="utf8",errors="replace")
        if result.returncode or "CHRONON lifecycle OK" not in text or not (instance/"paired.csv").exists():
            raise RuntimeError(log)
        raw=(instance/"paired.csv").read_bytes()
        expected=3841 if density else 1601 if press else 960
        if len(raw.splitlines())!=expected+1:
            raise ValueError("incomplete benchmark")
        (out/f"pair-{pair}.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
        print(f"Lifecycle OK, {expected} rows",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--press",action="store_true")
    parser.add_argument("--density",action="store_true",help="Run the fixed-permutation press density sweep")
    parser.add_argument("--batch",action="store_true",help="Compare batched and individual signals on the same bitmap clock type")
    args=parser.parse_args()
    args.density = args.density or args.batch
    args.press = args.press or args.density
    consumer="examples/press-mod" if args.press else "examples/sensor-mod"
    name="press-example-0.1.0-alpha.5" if args.press else "sensor-example-0.1.0-alpha.1"
    probe=ROOT/consumer/"build/libs"/(name+"-probe.jar")
    if "eula=true" not in (HOST/"eula.txt").read_text().splitlines():
        raise RuntimeError("Use an existing server installation with EULA acceptance")
    libraries=LIB if (WORK/ARGS).exists() else HOST/"libraries"
    with zipfile.ZipFile(MOD) as z:
        for name in z.namelist():
            if name.endswith(".class") and not name.startswith(("dev/chronon/api/","dev/chronon/neoforge/")):
                raise ValueError("Unexpected shipping class: "+name)
    WORK.mkdir(exist_ok=True)
    args.out.mkdir(parents=True,exist_ok=False)
    info=dict(library=digest(MOD),probe=digest(probe),world=digest(WORLD),jvm=FLAGS,
              os=platform.platform(),cpu=platform.processor(),logical_processors=os.cpu_count(),
              scripts={p:digest(ROOT/p) for p in ("tools/library_test.py","tools/lab.py","build.gradle.kts","settings.gradle.kts")},
              java=subprocess.check_output([BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
              libraries=manifest(libraries),args=ARGS.as_posix(),properties=PROPS,
              sources={p:manifest(ROOT/p/"src") for p in ("chronon-api","chronon-library","chronon-scheduler",consumer)})
    if args.density:
        info["jvm"]=["-Dchronon.density=true",*FLAGS]
    if args.batch:
        info["jvm"].insert(0,"-Dchronon.batchInputs=true")
    (args.out/"environment.json").write_text(json.dumps(info,indent=2))
    for pair in range(1,7 if args.press else 4):
        run(args.out,pair,libraries,probe,args.press,args.density,args.batch)
