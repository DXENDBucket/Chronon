"""Validate clock62 JVM runs and report within-process contrasts."""
import json
from pathlib import Path
from statistics import mean

import clock62_runs as d
import cross61_report as r
from cores53_report import measurements

ARMS = "PQBC"
CONTRASTS = ("PQ", "BC", "PB", "QC")
INTERACTION = "(P-B)-(Q-C)"
PHASES = {"all": None, "progress": False, "finish": True}
WINDOW, LENGTH = 16, 384


def join(job, rows, detail, meta):
    masks = d.cpu.masks(meta["cpus"])
    d.check(masks == meta["masks"], "CPU masks")
    high, low = masks["H"], masks["L"]
    original = meta["original"][job]
    both = high | low
    d.check(high > 0 and low > 0 and not (high & low) and original > 0
            and (original & both) == both, "original CPU mask")
    allowed = {"U": original, "H": high}
    script = d.modes(job)
    d.check(len(rows) == len(detail) == len(script) == LENGTH, "CPU coverage")
    for row, cpu, mode in zip(rows, detail, script, strict=True):
        tick = row["tick"]
        d.check(mode in allowed and cpu["mode"] == mode, "CPU script")
        d.check(cpu["tick"] == tick and cpu["cycles"] > 0, "CPU sample")
        mask = allowed[mode]
        for endpoint in (cpu["first"], cpu["last"]):
            d.check(0 <= endpoint < mask.bit_length() and (mask >> endpoint) & 1,
                    "CPU endpoint")
        yield dict(row, cpu=dict(cpu, on_h=bool(high & (1 << cpu["first"]))))


def read(root):
    folder = Path(root) / "runs"
    names = [j + suffix for j in d.JOBS
             for suffix in (".csv.gz", "-pressure.csv", "-cpu.csv.gz")]
    meta = r.old.manifest(folder, names)
    d.check(meta["jobs"] == d.JOBS and set(meta["original"]) == set(d.JOBS)
            and meta["plans"] == {j: list(map(list, d.plan(j))) for j in d.JOBS}
            and meta["flags"] == d.lab.FLAGS and meta["properties"] == d.lab.PROPS
            and set(meta["jars"]) == {"A", "X"}
            and len(set(meta["jars"].values())) == 2, "configuration")
    prev = json.loads(d.WITNESS.read_text())
    d.check(meta["sources"] == d.sources() and meta["generated"] == d.hashes()
            and meta["jars"]["A"] == prev["jars"]["A"] and meta["java"].split() == prev["java"].split()
            and len(meta["dll"]) == 64 and meta["rustc"], "provenance")
    data = {}
    for job in d.JOBS:
        raw = d.h.host.records(folder / (job + ".csv.gz"))
        rows = list(d.annotated(raw, job))
        detail = measurements(folder / (job + "-cpu.csv.gz"))
        rows = list(join(job, rows, detail, meta))
        gauges = r.r.pressure(folder / (job + "-pressure.csv"))
        d.check(len(rows) == WINDOW * len(gauges) == LENGTH, "window coverage")
        for i, gauge in enumerate(gauges):
            r.r.interval(rows[i * WINDOW:(i + 1) * WINDOW], gauge)
        data[job] = rows, gauges
    return data


def effects(process):
    means = {(p["phase"], p["job"], p["arm"]): p["mean_us"] for p in process}
    for phase in PHASES:
        values = {key: [] for key in (*CONTRASTS, INTERACTION)}
        for job in d.JOBS:
            m = {arm: means[phase, job, arm] for arm in ARMS}
            diffs = {a + b: m[a] - m[b] for a, b in CONTRASTS}
            diffs[INTERACTION] = diffs["PB"] - diffs["QC"]
            for key, value in diffs.items():
                values[key].append(value)
        for key, vals in values.items():
            # Count signs before display rounding.
            yield dict(phase=phase, contrast=key, avg_us=round(mean(vals), 3),
                       min_us=round(min(vals), 3), max_us=round(max(vals), 3),
                       negative=sum(v < 0 for v in vals), positive=sum(v > 0 for v in vals),
                       ties=sum(v == 0 for v in vals))


def report(root, out):
    """Write clock62 CSV tables to the requested output directory."""
    data = read(root)
    tables = r.analyze(data, ARMS, CONTRASTS)
    tables.pop("verdict")
    for p in tables["process"]:
        kind = PHASES[p["phase"]]
        samples = [t["cpu"] for t in data[p["job"]][0]
                   if t["t"] >= 0 and t["arm"] == p["arm"]
                   and (kind is None or bool(t["made"]) == kind)]
        p.update(mean_cycles=round(mean(c["cycles"] for c in samples)),
                 different_endpoints=sum(c["first"] != c["last"] for c in samples),
                 first_on_h=sum(c["on_h"] for c in samples))
    tables["effects"] = list(effects(tables["process"]))
    r.write(tables, out)


if __name__ == "__main__":
    r.cli(report)
