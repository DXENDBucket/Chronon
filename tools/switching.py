"""Compile the standalone switching lab against alpha.5 and collect paired traces."""
import argparse
import gzip
import json
import os
import platform
import subprocess
import tempfile
from pathlib import Path

from lab import ROOT, BIN, digest
from matrix import JAR, FLAGS

EXP = ROOT / "experiments/11"
SOURCES = [EXP / name for name in ("Switching.java", "Check.java", "Replay.java")]


def sources():
    return {p.name: digest(p) for p in [*SOURCES, JAR, Path(__file__), ROOT / "tools/matrix.py"]}


def run(out):
    if out:
        out.mkdir(parents=True, exist_ok=False)
    java = str(BIN / "java")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(BIN / "javac"), "-proc:none", "-cp", JAR, "-d", tmp, *SOURCES], check=True)
        invoke = [java, *FLAGS, "-cp", tmp+os.pathsep+str(JAR)]
        check = subprocess.check_output([*invoke, "Check"], text=True).strip()
        print(check, flush=True)
        if not out:
            return
        meta = dict(base=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
                    check=check, java=subprocess.check_output([java, "-version"], stderr=subprocess.STDOUT, text=True),
                    flags=FLAGS, os=platform.platform(), cpu=platform.processor(), logical=os.cpu_count(),
                    sources=sources())
        if os.name == "nt":
            meta["hardware"] = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
                "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize"],
                text=True).splitlines()
        for fork in range(6):
            print("Starting fork", fork, flush=True)
            with (out / f"run{fork}.log").open("wb") as log:
                raw = subprocess.check_output([*invoke, "Replay", str(fork)], stderr=log)
            (out / f"run{fork}.csv.gz").write_bytes(gzip.compress(raw, mtime=0))
        meta["files"] = {p.name: digest(p) for p in sorted(out.iterdir())}
        (out / "manifest.json").write_text(json.dumps(meta, indent=2)+"\n", encoding="utf8", newline="\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, nargs="?", help="fresh run directory, omit for differential checks only")
    run(parser.parse_args().out)
