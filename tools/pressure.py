"""Validate and replay experiment 10 timings against a fixed service budget."""
import argparse
import csv
import gzip
import json
import os
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

from lab import ROOT, BIN, digest
from matrix import FLAGS, JAR, SOURCE
from matrix_report import FIELDS, METRICS, NAMES, ORDERS, require, stats

PRESSURE = SOURCE.with_name("Pressure.java")
SIZES = [500000, 750000, 1000000, 1250000, 1500000]


def hashes(folder):
    return {p.name: digest(p) for p in [JAR, SOURCE, PRESSURE, Path(__file__), ROOT / "tools/matrix.py",
                                       *(folder / f"load{i}.csv.gz" for i in range(3))]}


def run(folder):
    folder.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run([str(BIN / "javac"), "-proc:none", "-cp", JAR, "-d", tmp, SOURCE, PRESSURE], check=True)
        for fork in range(3):
            raw = subprocess.check_output([str(BIN / "java"), *FLAGS, "-cp", tmp+os.pathsep+str(JAR),
                                           "Pressure", str(fork)])
            (folder / f"load{fork}.csv.gz").write_bytes(gzip.compress(raw, mtime=0))
    (folder / "hashes.json").write_text(json.dumps(hashes(folder), indent=2)+"\n", newline="\n")


def verify(folder, output):
    require(hashes(folder) == json.loads((folder / "hashes.json").read_text()), "pressure files changed")
    values = defaultdict(list)
    hashes_by_size = {}
    for fork in range(3):
        order = (SIZES, SIZES[::-1], [SIZES[(i*2+1) % len(SIZES)] for i in range(len(SIZES))])[fork]
        with gzip.open(folder / f"load{fork}.csv.gz", "rt", newline="") as f:
            rows = csv.reader(f)
            require(next(rows) == FIELDS.split(","), "header")
            for n in order:
                for s in range(36):
                    for pos, path in enumerate(ORDERS[(2*fork+s) % 6]):
                        row = next(rows)
                        prefix = fork, n, 5000, n//2, 1, 1, "CHANGE", s, 0, 1, pos, path
                        require(row[:12] == list(map(str, prefix)), row)
                        ns, cpu, alloc, calls, h = map(int, row[12:])
                        require(calls == n//2 and min(ns, cpu, alloc) >= 0 and
                                hashes_by_size.setdefault(n, h) == h, row)
                        values[n, int(path)].append((ns, cpu, alloc, 1))
            require(next(rows, None) is None, "extra rows")
    with output.open("w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(("n,path," + METRICS + ",f0_end_ns,f1_end_ns,f2_end_ns,peak_ns,over50ms_count").split(","))
        for (n, p), rows in sorted(values.items()):
            ends = []
            peak = 0
            for start in range(0, 108, 36):
                debt = 0
                for ns, *_ in rows[start:start+36]:
                    debt = max(0, debt + ns - 50_000_000)
                    peak = max(debt, peak)
                ends.append(debt)
            writer.writerow([n, NAMES[p], *[round(v, 4) for v in stats(rows)], *ends, peak,
                             sum(r[0] > 50_000_000 for r in rows)])
    print(len(values), "pressure cells checked")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.run:
        run(args.folder)
    verify(args.folder, args.output or args.folder.parent / "pressure.csv")
