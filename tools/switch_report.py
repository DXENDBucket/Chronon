"""Validate experiment 11 and regenerate paired reports and the finite-horizon model."""
import argparse
import csv
import gzip
import json
import math
import statistics as st
from collections import defaultdict, namedtuple
from pathlib import Path

from lab import digest
from switching import sources, FLAGS
from switch_model import analyze, calibrate, steps, threshold

LENGTHS = [1, 2, 4, 8, 16, 32, 64, 128]
PATHS = ["SCAN", "BITMAP", "EAGER", "HOLD8", "WAIT8", "MIRROR"]
Record = namedtuple("Record", "fork length t k pos path was event ns migration cpu alloc calls completed cancelled maintenance hash")


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def load(folder):
    meta = json.loads((folder / "manifest.json").read_text())
    require(meta["sources"] == sources() and meta["flags"] == FLAGS, "source or JVM drift")
    expected = {f"run{i}.{ext}" for i in range(6) for ext in ("log", "csv.gz")}
    require(set(meta["files"]) == expected, "missing raw files")
    for name, sha in meta["files"].items():
        require(digest(folder / name) == sha, name)
    states, checks = set(), {}
    for fork in range(6):
        order = [LENGTHS[((i if fork%2 == 0 else 7-i) + fork//2*3)%8] for i in range(8)]
        logs = (folder / f"run{fork}.log").read_text().splitlines()
        require(len(logs) == 20, "prelude log")
        for line, length in zip(logs[::2], [4, 16, *order]):
            require(line.startswith(f"length={length} "), line)
        states.update(logs[1::2])
        with gzip.open(folder / f"run{fork}.csv.gz", "rt", newline="") as stream:
            rows = csv.reader(stream)
            require(next(rows) == list(Record._fields), "header")
            for length in order:
                word = [i//length%2 for i in range(512)]
                modes = {p: [int(p == "BITMAP"), *steps(word, p, None, None)] for p in PATHS}
                for t, dense in enumerate(word):
                    k = 10000 if dense else 100
                    for pos in range(6):
                        path = PATHS[(t+fork+(pos if fork%2 == 0 else -pos))%6]
                        raw = next(rows)
                        r = Record(*(x if i == 5 else int(x) for i, x in enumerate(raw)))
                        prev, event = modes[path][t:t+2]
                        require(r[:8] == (fork, length, t, k, pos, path, prev, event), r)
                        switches = prev != event and path != "MIRROR"
                        extra = (464 if event else 480) if switches else (32 if path == "MIRROR" and not event else 0)
                        require(r[12:16] == (k+32, 12, 4, extra), r)
                        require(0 <= r.migration <= r.ns and min(r.cpu, r.alloc) >= 0, r)
                        require(switches or r.migration == 0, r)
                        require(checks.setdefault((t % 128, k), r.hash) == r.hash, "callback order")
                        yield r
            require(next(rows, None) is None, "extra rows")
    require(len(states) == 1 and states.pop().startswith("state="), "different final snapshots")


def write(folder, name, fields, rows):
    with (folder / name).open("w", newline="") as stream:
        out = csv.writer(stream, lineterminator="\n")
        out.writerow(fields.split())
        out.writerows(rows)


def measure(group):
    ns = sorted(r.ns for r in group)
    n = len(ns)
    return (n, round(st.fmean(ns), 2), *(ns[math.ceil(q*n/100)-1] for q in (50, 95, 99)),
            round(sum(t > 50_000_000 for t in ns)/n, 6),
            *(round(st.fmean(getattr(r, key) for r in group), 2) for key in ("cpu", "alloc", "migration")))


def report(folder, output):
    records = list(load(folder))
    output.mkdir(parents=True, exist_ok=True)
    groups, slices = defaultdict(list), defaultdict(list)
    for r in records:
        groups[r.length, r.path].append(r)
        slices[r.length, r.path, r.k, r.was, r.event].append(r)
    means = {key: [st.fmean(r.ns for r in group if r.fork == i) for i in range(6)]
             for key, group in groups.items()}
    summary = []
    for length in LENGTHS:
        scan = means[length, "SCAN"]
        for path in PATHS:
            g = groups[length, path]
            by_fork = means[length, path]
            summary.append((length, path, *measure(g), sum(r.event != r.was for r in g)//6,
                            sum(r.maintenance for r in g)//6, sum(x < y for x, y in zip(by_fork, scan)),
                            *(round(x, 2) for x in by_fork)))
    metrics = "samples mean_ns p50_ns p95_ns p99_ns over50ms_fraction cpu_ns alloc_bytes migration_ns"
    write(output, "summary.csv", "length path "+metrics+" switches_per_run maintenance_per_run wins_vs_scan f0 f1 f2 f3 f4 f5", summary)
    write(output, "segments.csv", "length path k was event "+metrics,
          ((*key, *measure(group)) for key, group in sorted(slices.items())))
    model = calibrate(records)
    worst, costs = analyze(model, LENGTHS)
    write(output, "offline.csv", "length path total_ns optimum_ns ratio event_ticks", costs)
    payload = dict(model=model, worst=worst, threshold=threshold(**model))
    (output / "model.json").write_text(json.dumps(payload, indent=2)+"\n", newline="\n")
    template = Path(__file__).with_name("switch_view.html")
    page = template.read_text(encoding="utf8").replace("__DATA__", json.dumps(dict(**payload, summary=summary)))
    (output / "switch.html").write_text(page, encoding="utf8", newline="\n")
    print(len(records), "paired path samples checked", model)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report(args.results, args.output or args.results.parent)
