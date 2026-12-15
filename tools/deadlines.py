"""Experiment 13. The probe only runs in temporary, loopback-only server copies."""
import argparse
import csv
import gzip
import io
import json
import os
import platform
import re
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path

from lab import ROOT, BIN, WORK, LIB, HOST, PROPS, ARGS, NF, digest, manifest
from matrix import JAR

EXP = ROOT/"experiments/13"
SNAPSHOT = ROOT/"experiments/01/results/snapshot.zip"
INPUT = ROOT/"experiments/12/results/inputs.json"
SCENES = ["alternate", "attack14", "block"]
COUNTS = [0, 10, 50, 100, 200, 500, 1000, 2500, 10000]
PATHS = ["SCAN", "EAGER", "MIRROR"]
FLAGS = ["-Xms512m", "-Xmx1536m", "-XX:+UseG1GC", "-Dfile.encoding=UTF-8"]
CORE = [ROOT/"experiments/11"/name for name in ("Switching.java","Check.java")]
SOURCES = [*CORE, *(EXP/name for name in ("DeadlineRun.java","Oracle.java","Server13.java","Tick13.java"))]
LIBRARIES = LIB if (WORK/ARGS).is_file() else HOST/"libraries"


def sources():
    return {p.relative_to(ROOT).as_posix():digest(p) for p in
            [*SOURCES, INPUT, SNAPSHOT, JAR, Path(__file__), ROOT/"tools/lab.py", ROOT/"tools/matrix.py"]}


def words():
    raw = json.loads(INPUT.read_text())
    return [raw[k] for k in SCENES]


def plan(fork):
    # Same logical server ticks across forks. Each path occupies each position once.
    runs = [(1, 200, i) for i in range(3)]
    cells = [(s, count) for count in COUNTS for s in range(len(SCENES))]
    for i in range(len(cells)):
        scene, count = cells[(i*11+5)%len(cells)]
        for j in range(3):
            runs.append((scene, count, (fork+j+i)%3))
    return runs


def compile_lab(tmp, server):
    classes = tmp/"classes"
    classes.mkdir()
    files = []
    for src in CORE:
        dest = tmp/src.name
        dest.write_text("package research.deadlines;\n"+src.read_text(encoding="utf8"),encoding="utf8")
        files.append(dest)
    files.extend(SOURCES[2:] if server else SOURCES[2:4])
    cp = [JAR]
    if server:
        cp += [LIBRARIES/NF.relative_to("libraries")/"neoforge-21.1.228-server.jar"]
        cp += [p for p in sorted(LIBRARIES.rglob("*.jar")) if not p.name.endswith(("-unpacked.jar","-slim.jar"))]
    args = ["-proc:none","-encoding","UTF-8","--release","21","-d",classes,"-cp",os.pathsep.join(map(str,cp)),*files]
    argfile = tmp/"javac.args"
    argfile.write_text("\n".join('"'+str(a).replace("\\","/")+'"' for a in args),encoding="utf8")
    subprocess.run([BIN/"javac","@"+str(argfile)],check=True)
    return classes


def oracle(tmp, classes):
    print("Checking every tick against the independent reference",flush=True)
    (tmp/"words.txt").write_text("\n".join(words()))
    raw = subprocess.check_output([BIN/"java","-Xmx768m","-cp",str(classes)+os.pathsep+str(JAR),
            "research.deadlines.Oracle",*map(str,COUNTS)],cwd=tmp,timeout=240)
    if len(raw.splitlines())!=len(SCENES)*len(COUNTS)*710+1:
        raise ValueError("incomplete reference")
    print("Oracle OK",flush=True)
    return raw


def probe_jar(tmp, classes):
    probe = tmp/"deadline-lab.jar"
    with zipfile.ZipFile(probe,"w",compression=zipfile.ZIP_DEFLATED) as jar:
        for p in sorted(classes.rglob("*.class")):
            if p.name not in ("Oracle.class","Check.class"):
                jar.write(p,p.relative_to(classes).as_posix())
        jar.writestr("META-INF/neoforge.mods.toml",'''modLoader="javafml"
loaderVersion="[4,)"
license="All Rights Reserved"
[[mods]]
modId="chronon_deadline_lab"
version="0.1.0"
displayName="Chronon Deadline Lab"
[[mixins]]
config="deadlines.mixins.json"
''')
        jar.writestr("deadlines.mixins.json",json.dumps(dict(required=True,minVersion="0.8",
            package="research.deadlines.mixin",compatibilityLevel="JAVA_21",mixins=["Tick13"],injectors={"defaultRequire":1})))
    return probe


def launch(out, fork, probe, expected):
    print("Starting dedicated server",fork,flush=True)
    with tempfile.TemporaryDirectory(dir=WORK,prefix="deadlines-") as temp:
        work = Path(temp)
        shutil.copytree(LIBRARIES,work/"libraries")
        shutil.copyfile(HOST/"eula.txt",work/"eula.txt")
        (work/"server.properties").write_text(PROPS,encoding="ascii")
        (work/"mods").mkdir()
        for jar in (JAR,probe):
            shutil.copyfile(jar,work/"mods"/jar.name)
        with zipfile.ZipFile(SNAPSHOT) as snap:
            snap.extractall(work/"world")
        (work/"words.txt").write_text("\n".join(words()))
        (work/"plan.txt").write_text("\n".join(",".join(map(str,r)) for r in plan(fork)))
        log = WORK/f"deadline-{out.name}-{fork}.log"
        with log.open("wb") as stream:
            result = subprocess.run([BIN/"java",*FLAGS,f"-Dchronon.deadlines={fork}","@"+ARGS.as_posix(),"nogui"],
                cwd=work,stdout=stream,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,timeout=480)
        match = re.search(r"DEADLINE_OK rows=(\d+) initBytes=(\d+)",log.read_text(encoding="utf8",errors="replace"))
        if result.returncode or not match or int(match[1])!=len(plan(fork))*710:
            raise RuntimeError(log)
        raw = (work/"ticks.csv").read_bytes()
        validate(raw, fork, expected)
        (out/f"server{fork}.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
        print("Matched",match[1],"ticks",flush=True)
        return int(match[2])


def reference(raw):
    return {(r["scene"],r["count"],r["step"]):r for r in
            (dict(zip(row.keys(),map(int,row.values()))) for row in csv.DictReader(io.StringIO(raw.decode())))}


def validate(raw, fork, expected):
    order = plan(fork)
    rows = csv.DictReader(io.StringIO(raw.decode()))
    first = None
    for i,(scene,count,path) in enumerate(order):
        for t in range(710):
            row = next(rows)
            x = {k:int(v) for k,v in row.items()}
            if first is None:
                first=x["server_tick"]
            ref = expected[scene,count,t]
            pending = ref["pending"] if x["event"] or path==2 else (0 if path else -1)
            deadline = ref["next"] if x["event"] or path==2 else -1
            if (x["block"]!=i or x["step"]!=t or x["server_tick"]!=first+i*710+t
                or x["queued"]!=pending or x["next"]!=deadline
                or any(x[k]!=ref[k] for k in ("calls","done","cancelled","hash","state"))
                or not 0<=x["migration"]<=x["logic"]<=x["wall"]):
                raise ValueError((fork,scene,count,path,t,x,ref))
    if next(rows,None) is not None:
        raise ValueError("extra ticks")


def run(out):
    if out and "eula=true" not in (HOST/"eula.txt").read_text().splitlines():
        raise RuntimeError("requires an existing accepted server installation")
    WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=WORK) as temp:
        tmp = Path(temp)
        before = sources()
        classes = compile_lab(tmp, bool(out))
        raw = oracle(tmp,classes)
        if not out:
            return
        out.mkdir(parents=True,exist_ok=False)
        (out/"reference.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
        expected = reference(raw)
        probe = probe_jar(tmp,classes)
        meta = dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                    java=subprocess.check_output([BIN/"java","-version"],stderr=subprocess.STDOUT,text=True),
                    flags=FLAGS,os=platform.platform(),cpu=platform.processor(),logical=os.cpu_count(),
                    sources=before,classes=manifest(classes),probe=digest(probe),libraries=manifest(LIBRARIES),
                    properties=PROPS,args=ARGS.as_posix())
        if os.name=="nt":
            meta["hardware"]=subprocess.check_output(["powershell.exe","-NoProfile","-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize"],
                text=True).splitlines()
        meta["init_bytes"]=[launch(out,f,probe,expected) for f in range(3)]
        if sources()!=before:
            raise RuntimeError("sources changed")
        meta["files"]={p.name:digest(p) for p in sorted(out.iterdir())}
        (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path,nargs="?",help="new run directory, omit for standalone checks")
    run(parser.parse_args().out)
