"""Validate and compare blocked writes with two direct paths and a direct-only replay."""
import argparse
import csv
import gzip
import io
import json
from collections import defaultdict
from pathlib import Path
from statistics import median

import deadlines as lab
import layout
from deadline_report import METRICS, FIELDS, require, stats, write

WINDOWS = ("D", "S", "run", "tail", "combined")
MEASURES = ("wall_mean", "wall_p50", "wall_p95", "wall_p99", "logic_mean", "logic_p99")
LABELS = ("scene", "extra", "fork", "window")


def verify(folder):
    meta = json.loads((folder / "manifest.json").read_text())
    require(meta["sources"] == layout.sources() and meta["flags"] == lab.FLAGS
            and meta["properties"] == lab.PROPS, "source or configuration drift")
    require(meta["order"] == [0, 3, 4, 1, 2, 5], "fork order")
    require(set(meta["files"]) == {f"server{f}.csv.gz" for f in range(layout.FORKS)}, "file set")
    for name, sha in meta["files"].items():
        require(lab.digest(folder / name) == sha, name)
    ref = lab.reference(gzip.decompress(layout.REF.read_bytes()))
    traces = lab.words()
    groups = defaultdict(list)
    spikes = []
    for f in range(layout.FORKS):
        raw = gzip.decompress((folder / f"server{f}.csv.gz").read_bytes())
        lab.validate(raw, f, ref)
        order = lab.plan(f)
        require(order == lab.plan(f % 3), "different replay positions")
        peak = marker = None
        for r in csv.DictReader(io.StringIO(raw.decode())):
            b, t = int(r["block"]), int(r["step"])
            s, n, p = order[b]
            data = tuple(int(r[k]) for k in FIELDS)
            sample = [f, int(r["server_tick"]), lab.SCENES[s], n, layout.PATHS[p], b, t, *data[:4]]
            if peak is None or sample[8] > peak[8]:
                peak = sample
            if sample[1] == 6000:
                marker = sample
            require(min(data) >= 0 and r["event"] == "1" and data[-2:] == (0, 0), r)
            if t == 709:
                require(r["queued"] == "0" and r["next"] == "-1", "unprocessed tasks")
            if b < 3 or t < 128:
                continue
            kind = traces[s][t - 128] if t < 640 else "tail"
            groups[s, n, f, p, kind].append(data)
        require(marker is not None, "missing tick 6000")
        spikes.extend([["max", *peak], ["tick6000", *marker]])
    return groups, spikes


def windows(groups, s, n, f, p):
    dense, sparse, tail = (groups[s, n, f, p, k] for k in ("D", "S", "tail"))
    require((len(dense), len(sparse), len(tail)) == (256, 256, 70), (s, n, f, p))
    return (dense, sparse, dense + sparse, tail, dense + sparse + tail)


def contrast(values):
    a, b, c = values
    base = (a + c) / 2
    return [a, b, c, round(b - base, 3), round(100 * (b / base - 1), 4),
            round(100 * abs(a - c) / base, 4), int(b < min(a, c)), int(b > max(a, c))]


def report(folder, out):
    groups, spikes = verify(folder)
    out.mkdir(exist_ok=True, parents=True)
    write(out, "spikes.csv", "selection fork server_tick scene extra path block step logic wall cpu alloc".split(), spikes)
    rows, pairs, pooled = [], [], []
    totals = defaultdict(list)
    for s, scene in enumerate(lab.SCENES):
        for n in lab.COUNTS:
            for f in range(layout.FORKS):
                by_path = [windows(groups, s, n, f, p) for p in range(3)]
                for i, win in enumerate(WINDOWS):
                    measures = []
                    for p, path in enumerate(layout.PATHS):
                        data = by_path[p][i]
                        result = stats(data)
                        rows.append([scene, n, f, win, path, *result])
                        measures.append(dict(zip(METRICS, result, strict=True)))
                        totals[f, win, path].extend(data)
                    for m in MEASURES:
                        pairs.append([scene, n, f, win, m, *contrast([v[m] for v in measures])])
    for (f, win, path), samples in sorted(totals.items()):
        pooled.append([f, win, path, *stats(samples)])
    write(out, "cells.csv", [*LABELS, "path", *METRICS], rows)
    write(out, "pooled.csv", ["fork", "window", "path", *METRICS], pooled)
    fields = [*LABELS, "metric", "direct", "middle", "repeat", "delta_ns", "delta_pct",
              "direct_gap_pct", "faster_both", "slower_both"]
    write(out, "pairs.csv", fields, pairs)
    summary = []
    for group, start in (("mixed", 0), ("direct_only", 3)):
        for win in WINDOWS:
            for m in MEASURES:
                subset = [r for r in pairs if start <= r[2] < start + 3 and r[3:5] == [win, m]]
                require(len(subset) == 81, "incomplete comparison")
                summary.append([group, win, m, *(median(r[i] for r in subset) for i in range(8, 11)),
                                *(sum(r[i] for r in subset) for i in (11, 12))])
    write(out, "summary.csv", ["group", "window", "metric", "median_delta_ns", "median_delta_pct",
                               "median_direct_gap_pct", "faster_both", "slower_both"], summary)
    view = Path(__file__).with_name("layout_view.html")
    (out / "layout.html").write_text(view.read_text(encoding="utf8").replace(
        "__PAIRS__", json.dumps(pairs, separators=(",", ":"))), encoding="utf8", newline="\n")
    print(sum(len(lab.plan(f)) * 710 for f in range(layout.FORKS)), "verified ticks,", len(rows), "rows")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ticks", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    report(args.ticks, args.output or args.ticks.parent)
