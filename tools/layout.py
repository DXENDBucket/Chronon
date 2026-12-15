"""Experiment 14. Frozen experiment 13 harness, replacing only its controller."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import tempfile

import deadlines as lab
import wheel

EXP = lab.ROOT / "experiments/14"
RUN = EXP / "LayoutRun.java"
REF = wheel.FIRST / "reference.csv.gz"
FORKS = 6
PATHS = ("direct", "middle", "repeat")


def sources():
    return {**wheel.sources(), **{p.relative_to(lab.ROOT).as_posix(): lab.digest(p)
                                  for p in (RUN, Path(__file__), REF)}}


def variant(src):
    # Keep a single source of truth for inputs, tick instrumentation and wheel.
    text = src.read_text(encoding="utf8")
    if src in lab.CORE:
        text = "package research.deadlines;\n" + text
    if src.name in ("Oracle.java", "Server13.java"):
        text = text.replace("DeadlineRun", "LayoutRun")
    edits = {
        "DeadlineRun.java": [
            ("final class DeadlineRun", "class DeadlineRun"),
            ("new Switching(PATHS[i],N,trace)", "new Switching(Switching.Policy.SCAN,N,trace)")],
        "Oracle.java": [("Check.queue(w,pending,next);", "p.wheel().check(w,pending,next);")],
        "Server13.java": [
            ("w.clock==null ? -1 : w.clock.pendingCount()", "run.wheel().pending"),
            ("w.clock==null ? Long.MAX_VALUE : w.clock.nextDeadline()", "run.wheel().next(w.tick)"),
            ("w.clock!=null && w.clock.pendingCount()!=0", "run.wheel().pending!=0")],
    }
    for old, new in edits.get(src.name, []):
        if text.count(old) != 1:
            raise ValueError((src.name, old))
        text = text.replace(old, new)
    return text


def compile_lab(tmp, server):
    classes = tmp / "classes"
    classes.mkdir()
    files = []
    for src in [*(lab.SOURCES if server else lab.SOURCES[:4]), wheel.WHEEL, RUN]:
        dest = tmp / src.name
        dest.write_text(variant(src), encoding="utf8", newline="\n")
        files.append(dest)
    cp = [lab.JAR]
    if server:
        cp.append(lab.LIBRARIES / lab.NF.relative_to("libraries") / "neoforge-21.1.228-server.jar")
        cp.extend(p for p in sorted(lab.LIBRARIES.rglob("*.jar"))
                  if not p.name.endswith(("-unpacked.jar", "-slim.jar")))
    args = ["-proc:none", "-encoding", "UTF-8", "--release", "21", "-d", classes,
            "-cp", os.pathsep.join(map(str, cp)), *files]
    argfile = tmp / "javac.args"
    argfile.write_text("\n".join('"' + str(a).replace("\\", "/") + '"' for a in args), encoding="utf8")
    subprocess.run([lab.BIN / "javac", "@" + str(argfile)], check=True)
    (tmp / "words.txt").write_text("\n".join(lab.words()))
    for name in ["Wheel", "LayoutRun"]:
        subprocess.run([lab.BIN / "java", "-cp", str(classes) + os.pathsep + str(lab.JAR),
                        "research.deadlines." + name], cwd=tmp, check=True)
    return classes


def run(out):
    original = json.loads((wheel.FIRST / "manifest.json").read_text())
    if lab.sources() != original["sources"] or lab.digest(REF) != original["files"][REF.name]:
        raise ValueError("experiment 13 drift")
    if out and "eula=true" not in (lab.HOST / "eula.txt").read_text().splitlines():
        raise RuntimeError("requires an accepted server installation")
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp = Path(temp)
        before = sources()
        classes = compile_lab(tmp, bool(out))
        raw = lab.oracle(tmp, classes)
        if raw.splitlines() != gzip.decompress(REF.read_bytes()).splitlines():
            raise ValueError("reference drift")
        if not out:
            return
        java = subprocess.check_output([lab.BIN / "java", "-version"], stderr=subprocess.STDOUT, text=True)
        if lab.manifest(lab.LIBRARIES) != original["libraries"] or java != original["java"]:
            raise ValueError("runtime drift")
        out.mkdir(parents=True, exist_ok=False)
        probe = lab.probe_jar(tmp, classes)
        meta = dict(base=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=lab.ROOT, text=True).strip(),
                    sources=before, classes=lab.manifest(classes), probe=lab.digest(probe),
                    flags=lab.FLAGS, properties=lab.PROPS, java=java, logical=os.cpu_count())
        if os.name == "nt":
            meta["hardware"] = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"], text=True).splitlines()
        table = lab.reference(raw)
        # Interleave the two groups. Every direct-only fork replays the same block
        # order as its mixed partner, including the same warm-up positions.
        meta["order"] = [0, 3, 4, 1, 2, 5]
        meta["init_bytes"] = {}
        for f in meta["order"]:
            meta["init_bytes"][f] = lab.launch(out, f, probe, table)
        if before != sources():
            raise ValueError("sources changed")
        meta["files"] = {p.name: lab.digest(p) for p in sorted(out.iterdir())}
        (out / "manifest.json").write_text(json.dumps(meta, indent=2) + "\n", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, nargs="?", help="new server output directory, omit for standalone checks")
    run(parser.parse_args().out)
