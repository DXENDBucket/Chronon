"""Independent registration-order control for experiment 10."""
import argparse
import csv
import json
import os
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

from lab import ROOT, BIN, digest
from matrix import FLAGS, JAR, SOURCE
from matrix_report import METRICS, NAMES, ORDERS, require, stats

CONTROL = SOURCE.with_name("Mapping.java")
COUNTS = [100, 250, 500, 750, 1000, 1563, 1564, 2000, 10000, 50000, 100000]
MAPS = ["same", "reverse", "shuffled"]


def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(BIN / "javac"), "-proc:none", "-cp", JAR, "-d", tmp, SOURCE, CONTROL], check=True)
        for fork in range(3):
            with (folder / f"map{fork}.csv").open("wb") as out:
                subprocess.run([str(BIN / "java"), *FLAGS, "-cp", tmp+os.pathsep+str(JAR),
                                "Mapping", str(fork)], stdout=out, check=True)
    (folder / "hashes.json").write_text(json.dumps(hashes(folder), indent=2)+"\n", newline="\n")


def hashes(folder):
    return {p.name: digest(p) for p in [JAR, SOURCE, CONTROL, Path(__file__), ROOT / "tools/matrix.py",
                                       *(folder / f"map{i}.csv" for i in range(3))]}


def verify(folder, output):
    require(hashes(folder) == json.loads((folder / "hashes.json").read_text()), "mapping files changed")
    values = defaultdict(list)
    checks = {}
    for fork in range(3):
        order = (COUNTS, COUNTS[::-1], [COUNTS[(j*5+2) % len(COUNTS)] for j in range(len(COUNTS))])[fork]
        with (folder / f"map{fork}.csv").open(newline="") as f:
            rows = csv.reader(f)
            require(next(rows) == "fork,k,sample,slot,mapping,pos,path,ns,cpu,alloc,calls,hash".split(","), "header")
            for k in order:
                for s in range(12):
                    for slot, m in enumerate(ORDERS[(s+2*fork) % 6]):
                        for pos, p in enumerate(ORDERS[(s+2*fork+int(m)) % 6]):
                            row = list(map(int, next(rows)))
                            require(row[:7] == [fork, k, s, slot, int(m), pos, int(p)], row)
                            ns, cpu, alloc, calls, check = row[7:]
                            require(calls == k and min(ns, cpu, alloc) >= 0 and
                                    checks.setdefault(k, check) == check, row)
                            values[k, int(m), int(p)].append((ns, cpu, alloc, 1))
            require(next(rows, None) is None, "extra rows")
    with output.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("k,mapping,path," + METRICS).split(","))
        for (k, m, p), rows in sorted(values.items()):
            writer.writerow([k, MAPS[m], NAMES[p], *[round(v, 4) for v in stats(rows)]])
    print(len(values), "mapping cells checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.run:
        run(args.folder)
    verify(args.folder, args.output or args.folder.parent / "mapping.csv")
