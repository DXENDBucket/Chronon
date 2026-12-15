"""Run the standalone scheduler matrix in three sequential JVMs."""
import argparse
import gzip
import json
import platform
import subprocess
import tempfile
from pathlib import Path

from lab import ROOT, BIN, digest

SOURCE = ROOT / "experiments/10/Matrix.java"
JAR = ROOT / "dist/chronon-neoforge-1.21.1-0.1.0-alpha.5.jar"
FLAGS = ["-Xms512m", "-Xmx1280m", "-XX:+UseG1GC", "-Dfile.encoding=UTF-8"]


def run(out):
    import os
    out.mkdir(parents=True, exist_ok=False)
    java = str(BIN / "java")
    meta = dict(jar=digest(JAR), source=digest(SOURCE), runner=digest(Path(__file__)),
                base=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                java=subprocess.check_output([java, "-version"], stderr=subprocess.STDOUT, text=True),
                flags=FLAGS, os=platform.platform(), cpu=platform.processor(), logical=os.cpu_count())
    if os.name == "nt":
        meta["hardware"] = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize"],
            text=True).splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(BIN / "javac"), "-proc:none", "-cp", JAR, "-d", tmp, SOURCE], check=True)
        for fork in range(3):
            raw = Path(tmp) / "rows.csv"
            log = out / f"run{fork}.log"
            print(f"Starting JVM {fork}", flush=True)
            with raw.open("wb") as stream, log.open("wb") as err:
                subprocess.run([java, *FLAGS, "-cp", tmp+os.pathsep+str(JAR), "Matrix", str(fork)],
                               stdout=stream, stderr=err, check=True)
            print(log.read_text(), flush=True)
            (out / f"run{fork}.csv.gz").write_bytes(gzip.compress(raw.read_bytes(), mtime=0))
    meta["files"] = {p.name: digest(p) for p in sorted(out.iterdir())}
    (out / "manifest.json").write_text(json.dumps(meta, indent=2)+"\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    run(parser.parse_args().out)
