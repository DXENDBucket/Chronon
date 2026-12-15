"""Verify the recorded inputs and regenerate the round 02 comparison tables."""
import hashlib
import json
import subprocess
import sys
import zipfile

import analyze
import replay
from lab import ROOT, digest


def verify(folder):
    meta = json.loads((folder/"environment.json").read_text())
    baseline = ROOT/"experiments/01"
    if (folder/"plan.csv").read_text() != (ROOT/"experiments/02/host.csv").read_text():
        raise ValueError("input plan changed")
    with zipfile.ZipFile(baseline/"results/snapshot.zip") as z:
        actual = {i.filename:hashlib.sha256(z.read(i)).hexdigest()
                  for i in z.infolist() if not i.is_dir()}
    if actual != meta["snapshot"]:
        raise ValueError("snapshot changed")
    if digest(ROOT/"Cargo.lock") != meta["lock"]:
        raise ValueError("Cargo.lock changed")
    for module, sources in meta["src"].items():
        for name, expected in sources.items():
            if digest(ROOT/module/"src"/name) != expected:
                raise ValueError("measured code changed: "+name)
    for name, expected in meta["scripts"].items():
        if digest(ROOT/"tools"/name) != expected:
            raise ValueError("measured tool changed: "+name)


if __name__ == "__main__":
    subprocess.run([sys.executable,ROOT/"experiments/01/tests/evidence.py"],check=True)
    results = ROOT/"experiments/02/results"
    verify(results/"host")
    analyze.analyze(results/"host")
    replay.summarize(results/"kernel",replay.verify_host(results/"host"))
