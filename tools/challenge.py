"""Build the exact witness suite and run the Java 21 paired replays."""
import argparse
import gzip
import json
import os
import platform
import subprocess
import tempfile
from pathlib import Path

from adversary import EXP, MODEL, certify, scenarios, sweep, verify_small
from lab import ROOT, BIN, digest
from matrix import FLAGS, JAR

MIX = EXP / "mix.json"
JAVA = [ROOT/"experiments/11"/name for name in ("Switching.java", "Check.java")] + [EXP/"Challenge.java"]


def sources():
    return {p.name: digest(p) for p in [*JAVA, MIX, MODEL, JAR, Path(__file__),
            *(ROOT / "tools" / name for name in ("switch_model.py", "matrix.py", "adversary.py"))]}


def prepare():
    verify_small()
    frontier = sweep()
    best, words = scenarios(frontier)
    weights, lower, upper, witness = certify(json.loads(MIX.read_text()))
    words["attackMix"] = witness
    if best != 14 or len(words)!=len(set(words.values())):
        raise ValueError("unexpected suite")
    print("Best threshold", best, float(frontier[best][0]), "mixed bounds", float(lower), float(upper), flush=True)
    return frontier, words, weights


def run(out):
    initial = sources()
    _, words, weights = prepare()
    out.mkdir(parents=True, exist_ok=False)
    java = str(BIN / "java")
    meta = dict(base=subprocess.check_output(["git","rev-parse","HEAD"],cwd=ROOT,text=True).strip(),
                java=subprocess.check_output([java,"-version"],stderr=subprocess.STDOUT,text=True),
                flags=FLAGS, os=platform.platform(), logical=os.cpu_count(), cpu=platform.processor(), sources=initial)
    if os.name == "nt":
        meta["hardware"] = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command",
            "(Get-CimInstance Win32_Processor).Name; (Get-CimInstance Win32_OperatingSystem).TotalVisibleMemorySize"],
            text=True).splitlines()
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(BIN/"javac"), "-proc:none", "-cp", JAR, "-d", tmp, *JAVA], check=True)
        invoke = [java, *FLAGS, "-cp", tmp+os.pathsep+str(JAR)]
        meta["check"] = subprocess.check_output([*invoke, "Check"], text=True).strip()
        trace = Path(tmp)/"inputs.txt"
        trace.write_text(",".join(str(weights.get(i,0)) for i in range(1,258))+"\n"+"\n".join(words.values()))
        (out/"inputs.json").write_text(json.dumps(words,indent=2)+"\n",newline="\n")
        for fork in range(6):
            print("Starting fork", fork, flush=True)
            with (out/f"run{fork}.log").open("wb") as log:
                raw = subprocess.check_output([*invoke,"Challenge",str(fork),trace],stderr=log)
            (out/f"run{fork}.csv.gz").write_bytes(gzip.compress(raw,mtime=0))
    if sources() != initial:
        raise RuntimeError("sources changed")
    meta["files"] = {p.name:digest(p) for p in sorted(out.iterdir())}
    (out/"manifest.json").write_text(json.dumps(meta,indent=2)+"\n",newline="\n")


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out",type=Path)
    run(parser.parse_args().out)
