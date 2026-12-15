"""Counterfactual timing model using measured paired tick components, no game required."""
import csv
import gzip
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "01-sprint": ("01/results/latency", ("base", "index")),
    "01-paced": ("01/results/capacity", ("base", "index")),
    "02-sprint": ("02/results/host", ("index", "java", "rust")),
}
TARGETS = (10000, 1000, 100)


def percentile(values, p):
    return sorted(values)[math.ceil(len(values) * p) - 1]


def rows(path, mode):
    # Preserve covariance. The tail of a difference cannot be found by subtracting percentiles.
    groups = defaultdict(list)
    for pair in range(1, 4):
        with gzip.open(ROOT/"experiments"/path/f"{pair}-{mode}.csv.gz", "rt") as handle:
            for row in csv.DictReader(handle):
                if int(row["t"]) < 0:
                    continue
                wall = int(row["wall_ns"])
                query = int(row["query_batch_ns"])
                if not 0 <= query <= wall:
                    raise ValueError(row)
                groups[row["phase"]].append((wall-query, query))
    return groups


def required(samples, target, p=.99):
    """Minimum query speedup for >= p fraction of ticks at or below target (ns)."""
    def factor(rest, query):
        if rest + query <= target:
            return 1.
        return query / (target-rest) if rest < target else math.inf
    return percentile([factor(b, q) for b, q in samples], p)


def churn():
    folder = ROOT/"experiments/03"
    groups = defaultdict(list)
    with (folder/"churn.csv").open() as f:
        for r in csv.DictReader(f):
            groups[r["phase"]].append(r)
    if len(groups) != 4:
        raise ValueError("unexpected trace set")
    with (folder/"summary.csv").open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f)
        fields = ("changed", "dirty1", "dirty2", "dirty4", "dirty8", "dirty16")
        w.writerow(["phase","ticks","queries","changed_total"]+[k+"_per_tick" for k in fields]+["same_among_dirty4_pct"])
        for name,group in groups.items():
            if [int(r["t"]) for r in group] != list(range(240)):
                raise ValueError(name)
            sums = [sum(int(r[k]) for r in group) for k in fields]
            w.writerow([name,240,1024*240,sums[0]]+[round(x/240,6) for x in sums]+
                       [round(100*(1-sums[0]/sums[3]),6)])


def main():
    churn()
    output = ROOT/"docs"
    data = {}
    with (output/"budget.csv").open("w", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["run", "phase", "mode", "samples", "mean_us", "p99_us",
                         "query_mean_us", "other_mean_us", "other_p99_us", "max_us"] +
                        [f"query_speedup_for_p99_{t}us" for t in TARGETS])
        for run,(path,modes) in SOURCES.items():
            for mode in modes:
                for phase, samples in rows(path, mode).items():
                    other, query = zip(*samples)
                    wall = [b+q for b,q in samples]
                    stats = (statistics.fmean(wall), percentile(wall,.99), statistics.fmean(query),
                             statistics.fmean(other), percentile(other,.99), max(wall))
                    speeds = [required(samples,t*1000) for t in TARGETS]
                    writer.writerow([run,phase,mode,len(samples)] + [round(x/1000,4) for x in stats] +
                                    [round(k,5) if math.isfinite(k) else "unreachable" for k in speeds])
                    data[f"{run} / {phase} / {mode}"] = samples
    template = Path(__file__).with_name("budget.html").read_text(encoding="utf8")
    (output/"budget.html").write_text(template.replace("/*DATA*/",json.dumps(data,separators=(",",":"))),
                                       encoding="utf8")


if __name__ == "__main__":
    main()
