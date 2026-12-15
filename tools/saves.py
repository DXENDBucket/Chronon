"""Experiment 15. Time saves during the full experiment 14 replay in isolated worlds."""
import argparse
import gzip
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

import deadlines as lab
import layout

EXP = lab.ROOT / "experiments/15"
EXTRA = [EXP / name for name in ("Clocks.java", "Save15.java")]
MIXINS = ["Tick13","SaveClock","LevelClock","MapClock","SerializeClock","DataClock","PlayersClock","SubmitClock","StorageClock"]
FORKS = [0, 3, 4, 1, 2, 5]


def sources():
    return {**layout.sources(), **{p.relative_to(lab.ROOT).as_posix(): lab.digest(p)
            for p in [Path(__file__), *EXTRA, layout.EXP / "ticks/manifest.json"]}}


def build(tmp):
    classes = layout.compile_lab(tmp, True)
    # Link the save clocks to the frozen harness in the temporary build only.
    replacements = {
        "Tick13.java": [("Server13.start(", "if (research.deadlines.Save15.RELOAD) { "
                         "research.deadlines.Save15.reload((MinecraftServer)(Object)this); return; }\n        Server13.start(")],
        "Server13.java": [("queue=server.getPendingTasksCount();", "Save15.before(server);\n        queue=server.getPendingTasksCount();"),
                          ("long wall=System.nanoTime()-begin;", "Save15.extra(server);\n"
                           "        long end15=System.nanoTime();\n        long wall=end15-begin;\n"
                           "        Save15.ends[server.getTickCount()]=end15;"),
                          ("server.halt(false);", "try { Save15.export(); } catch (IOException e) "
                           "{ throw new UncheckedIOException(e); }\n        server.halt(false);")]}
    for name, edits in replacements.items():
        src = tmp / name
        code = src.read_text(encoding="utf8")
        for old, new in edits:
            if code.count(old) != 1:
                raise ValueError(name)
            code = code.replace(old, new)
        src.write_text(code, encoding="utf8", newline="\n")
    argfile = tmp / "javac.args"
    with argfile.open("a", encoding="utf8") as stream:
        stream.write("\n")
        for src in EXTRA:
            stream.write('"'+src.as_posix()+'"\n')
    subprocess.run([lab.BIN / "javac", "@" + str(argfile)], check=True)
    original = lab.probe_jar(tmp, classes)
    probe = tmp / "saves-lab.jar"
    with zipfile.ZipFile(original) as src, zipfile.ZipFile(probe, "w", zipfile.ZIP_DEFLATED) as jar:
        for name in src.namelist():
            data = src.read(name)
            if name.endswith(".mixins.json"):
                config = json.loads(data)
                config["mixins"] = MIXINS
                data = json.dumps(config).encode()
            jar.writestr(name, data)
    return classes, probe


def start(work, f, reload):
    mode = "reload" if reload else "measure"
    print(mode, f, flush=True)
    log = lab.WORK / f"save15-{mode}-{f}.log"
    prop = lab.PROPS + ("level-name=checkpoint\n" if reload else "")
    (work / "server.properties").write_text(prop, encoding="ascii")
    with log.open("wb") as stream:
        status = subprocess.run([lab.BIN / "java", *lab.FLAGS, f"-Dchronon.deadlines={f}",
                                 "-Dchronon.reload=" + str(reload).lower(), "@" + lab.ARGS.as_posix(), "nogui"],
                                cwd=work, stdout=stream, stderr=subprocess.STDOUT,
                                stdin=subprocess.DEVNULL, timeout=300)
    text = log.read_text(encoding="utf8", errors="replace")
    marker = r"RELOAD_OK gameTime=(\d+) barrels=36" if reload else r"DEADLINE_OK rows=59640 initBytes=(\d+)"
    match = re.search(marker, text)
    if status.returncode or not match or "Failed to save" in text:
        raise RuntimeError(log)
    return int(match[1])


def launch(out, f, probe, ref):
    with tempfile.TemporaryDirectory(dir=lab.WORK, prefix="save15-") as temp:
        work = Path(temp)
        shutil.copytree(lab.LIBRARIES, work / "libraries")
        shutil.copyfile(lab.HOST / "eula.txt", work / "eula.txt")
        (work / "mods").mkdir()
        for jar in (lab.JAR, probe):
            shutil.copyfile(jar, work / "mods" / jar.name)
        with zipfile.ZipFile(lab.SNAPSHOT) as snapshot:
            snapshot.extractall(work / "world")
        (work / "words.txt").write_text("\n".join(lab.words()))
        (work / "plan.txt").write_text("\n".join(",".join(map(str, row)) for row in lab.plan(f)))
        init = start(work, f, False)
        raw = (work / "ticks.csv").read_bytes()
        lab.validate(raw, f, ref)
        (out / f"server{f}.csv.gz").write_bytes(gzip.compress(raw, mtime=0))
        for name in ("events", "writes"):
            shutil.copyfile(work / (name+".csv"), out / f"{name}{f}.csv")
        print((work / "events.csv").read_text(), flush=True)
        level_sha = lab.digest(work / "checkpoint/level.dat")
        game = start(work, f, True)
        return dict(init_bytes=init, reload_game_time=game, checked_barrels=36, level_sha256=level_sha)


def run(out, pilot):
    previous = json.loads((layout.EXP / "ticks/manifest.json").read_text())
    if previous["sources"] != layout.sources():
        raise ValueError("experiment 14 drift")
    if "eula=true" not in (lab.HOST / "eula.txt").read_text().splitlines():
        raise RuntimeError("requires accepted test server")
    original = json.loads((lab.EXP / "results/manifest.json").read_text())
    java = subprocess.check_output([lab.BIN / "java", "-version"], stderr=subprocess.STDOUT, text=True)
    if lab.manifest(lab.LIBRARIES) != original["libraries"] or java != original["java"]:
        raise ValueError("runtime drift")
    lab.WORK.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=lab.WORK) as temp:
        tmp = Path(temp)
        before = sources()
        classes, probe = build(tmp)
        ref = lab.reference(gzip.decompress(layout.REF.read_bytes()))
        out.mkdir(parents=True, exist_ok=False)
        meta = dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=lab.ROOT,text=True).strip(),
                    sources=before, classes=lab.manifest(classes), probe=lab.digest(probe), flags=lab.FLAGS,
                    properties=lab.PROPS, java=java, logical=os.cpu_count(), order=FORKS[:1] if pilot else FORKS)
        if os.name == "nt":
            meta["hardware"] = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize;"
                "[Environment]::OSVersion.Version.ToString()"], text=True).splitlines()
        meta["checks"] = {f: launch(out, f, probe, ref) for f in meta["order"]}
        if sources() != before:
            raise ValueError("source changes during run")
        meta["files"] = {p.name: lab.digest(p) for p in sorted(out.iterdir())}
        (out / "manifest.json").write_text(json.dumps(meta, indent=2)+"\n", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="new output directory")
    parser.add_argument("--pilot", action="store_true", help="one process and reload to validate setup")
    args = parser.parse_args()
    run(args.out, args.pilot)
