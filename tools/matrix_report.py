"""Validate every paired sample and regenerate experiment 10 without starting Java."""
import argparse
import csv
import gzip
import io
import itertools
import json
import math
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from lab import ROOT, digest
from matrix import JAR, SOURCE, FLAGS

SIZES = [16, 64, 256, 1000, 4000, 16000, 64000, 100000, 1000000]
RATES = [0, 1, 10, 100, 1000, 5000, 10000]
ORDERS = ["012", "120", "201", "210", "102", "021"]
PHASES = ["CHANGE", "TIMER", "BURST", "CHURN"]
NAMES = ["scan", "buckets", "bitmap"]
FIELDS = "fork,n,bp,k,layout,work,phase,sample,idle,ticks,pos,path,ns,cpu,alloc,calls,hash"
KEYS = "n,bp,k,layout,work,phase,idle"
METRICS = "blocks,ticks_per_block,mean_ns,p50_ns,p95_ns,p99_ns,over50ms_fraction,cpu_ns,alloc_bytes,f0_ns,f1_ns,f2_ns"


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def samples(n):
    return 24 if n <= 1000 else 12 if n <= 16000 else 6 if n <= 100000 else 2


def read(folder):
    meta = json.loads((folder / "manifest.json").read_text())
    require(meta["source"] == digest(SOURCE) and meta["jar"] == digest(JAR)
            and meta["runner"] == digest(ROOT / "tools/matrix.py") and meta["flags"] == FLAGS,
            "benchmark or binary changed")
    expected = {f"run{i}.{ext}" for i in range(3) for ext in ("log", "csv.gz")}
    require(set(meta["files"]) == expected, "missing files")
    for name, sha in meta["files"].items():
        require(digest(folder / name) == sha, name)
    data = defaultdict(lambda: [[], [], []])
    for fork in range(3):
        order = (SIZES, SIZES[::-1], [SIZES[(4*i+2) % len(SIZES)] for i in range(len(SIZES))])[fork]
        with gzip.open(folder / f"run{fork}.csv.gz", "rt", newline="") as stream:
            rows = csv.reader(stream)
            require(next(rows) == FIELDS.split(","), "header")
            for n, phase, work, layout, bp in itertools.product(order, PHASES, range(3), range(3), RATES):
                k = (n * bp + 5000) // 10000
                for s, idle in itertools.product(range(samples(n)), range(2 if phase == "BURST" else 1)):
                    ticks = (7 if idle else 1) if phase == "BURST" else max(1, 1024 // n)
                    key = n, bp, k, layout, work, phase, idle
                    for pos, path in enumerate(ORDERS[(fork * 2 + s) % 6]):
                        row = next(rows)
                        prefix = fork, n, bp, k, layout, work, phase, s, idle, ticks, pos, path
                        require(row[:12] == list(map(str, prefix)), (row, prefix))
                        ns, cpu, alloc, calls, checksum = map(int, row[12:])
                        if pos == 0:
                            first = checksum
                        require(min(ns, cpu, alloc) >= 0 and calls == (0 if idle else k * ticks)
                                and first == checksum, row)
                        data[key][int(path)].append((ns / ticks, cpu / ticks, alloc / ticks, ticks))
            require(next(rows, None) is None, "trailing data")
    return data


def stats(values):
    times = [v[0] for v in values]
    count = len(times)
    block = values[0][3]
    step = count // 3
    means = [statistics.fmean(times[i:i+step]) for i in range(0, count, step)]
    times.sort()
    return [count, block, statistics.fmean(times),
            *(times[math.ceil(q*count/100)-1] for q in (50, 95, 99)),
            sum(t > 50_000_000 for t in times) / count,
            statistics.fmean(v[1] for v in values), statistics.fmean(v[2] for v in values), *means]


def beats(a, b, forks=3):
    # A fixed path must save both 10% and 100 ns in each process.
    return all(b[i] - a[i] >= max(100, b[i] * .1) for i in range(forks))


def classify(means, forks=3):
    if all(beats(means[0], event, forks) for event in means[1:]):
        return "scan"
    wins = [i for i in (1, 2) if beats(means[i], means[0], forks)]
    for i in wins:
        if beats(means[i], means[3-i], forks):
            return NAMES[i]
    return "event" if wins else "uncertain"


def train(means):
    eligible = [i for i in (1, 2) if beats(means[i], means[0], 2)]
    return min(eligible, key=lambda i: sum(means[i][:2]), default=0)


def policies(primary, output):
    # Equal weight per nominal scenario. Exclude the seven idle ticks after a burst.
    features = {"rate": (1,), "rate_phase": (1, 5), "size_rate": (0, 1), "size_rate_phase": (0, 1, 5),
                "size_rate_phase_layout": (0, 1, 5, 3), "all": (0, 1, 5, 3, 4)}
    with (output / "policy.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["features", "test_fork", "cells", "event_picks", "wins_vs_scan",
                         "losses_vs_scan", "misses_vs_best", "worst_extra_vs_scan_ns"])
        for name, keys in features.items():
            groups = defaultdict(list)
            for key, times in primary.items():
                groups[tuple(key[i] for i in keys)].append(times)
            for test in range(3):
                picks = wins = losses = misses = worst = 0
                for group in groups.values():
                    means = [[statistics.fmean(t[p][f] for t in group) for f in range(3) if f != test]
                             for p in range(3)]
                    pick = train(means)
                    for times in group:
                        scan, chosen = times[0][test], times[pick][test]
                        best = min(t[test] for t in times)
                        picks += pick != 0
                        wins += scan - chosen >= max(100, .1 * scan)
                        losses += chosen - scan >= max(100, .1 * scan)
                        misses += chosen - best >= max(100, .1 * best)
                        worst = max(worst, chosen - scan)
                writer.writerow([name, test, len(primary), picks, wins, losses, misses, round(worst, 4)])


def generate(folder, output):
    from matrix_view import render
    data = read(folder)
    detail, choices = io.StringIO(), io.StringIO()
    summary, decisions = (csv.writer(f, lineterminator="\n") for f in (detail, choices))
    summary.writerow((KEYS + ",path," + METRICS).split(","))
    decisions.writerow((KEYS + ",screen,trained_path,test_ns,test_scan_ns,test_best_ns").split(","))
    screens = Counter()
    table = {}
    primary = {}
    for key, records in sorted(data.items()):
        n, bp, k, layout, work, phase, idle = key
        metrics = [[round(x, 4) for x in stats(r)] for r in records]
        for name, values in zip(NAMES, metrics):
            summary.writerow((*key, name, *values))
        means = [m[-3:] for m in metrics]
        screen = classify(means)
        # Train on the first two JVMs only. Default to scan in ambiguous cells.
        pick = train(means)
        decisions.writerow((*key, screen, NAMES[pick], means[pick][2], means[0][2], min(m[2] for m in means)))
        if not idle:
            screens[screen] += 1
            primary[key] = means
        table[f"{phase}.{work}.{layout}.{idle}.{n}.{bp}"] = [k, screen, metrics]
    output.mkdir(parents=True, exist_ok=True)
    policies(primary, output)
    (output / "summary.csv.gz").write_bytes(gzip.compress(detail.getvalue().encode(), mtime=0))
    (output / "choices.csv").write_text(choices.getvalue(), encoding="utf8", newline="\n")
    (output / "matrix.html").write_text(render(SIZES, RATES, table), encoding="utf8", newline="\n")
    print(sum(screens.values()), "primary cells,", len(table), "including idle blocks", dict(screens))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    generate(args.results, args.output or args.results.parent)
